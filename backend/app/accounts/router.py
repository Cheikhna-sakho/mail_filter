"""/accounts routes: list, connect and remove a mailbox."""

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func
from sqlmodel import delete, select

from app.connectors.imap.connector import ImapConnector
from app.connectors.type import ConnectorError
from app.database.database import session
from app.embeddings.model import Embedding
from app.keychain import keychain
from app.labels.model import MailLabel
from app.mails.model import Mail
from app.sorting.service import sort_mails

from .model import Account
from .service import detected_auth_servers
from .type import AccountOut, AuthServerChoice, NewImapAccount

router = APIRouter(tags=["accounts"])


def _to_out(account: Account, mail_count: int, detected=None) -> AccountOut:
    server, with_name, with_header = detected or (None, 0, 0)
    return AccountOut(id=account.id, type=account.type, address=account.address, name=account.name,
                      server=account.config.get("server"), status=account.status, error=account.error,
                      last_sync=account.last_sync, mail_count=mail_count, auth_server=account.auth_server,
                      auth_server_detected=server, auth_server_detected_mails=with_name,
                      auth_server_mails=with_header)


def _account_out(s, account: Account) -> AccountOut:
    count = s.exec(select(func.count(Mail.id)).where(Mail.account_id == account.id)).one()
    return _to_out(account, count, detected_auth_servers(s).get(account.id))


@router.get("/accounts", response_model=list[AccountOut])
def list_accounts(request: Request):
    with session(request.app.state.engine) as s:
        accounts = s.exec(select(Account).order_by(Account.id)).all()
        counts = dict(s.exec(select(Mail.account_id, func.count(Mail.id)).group_by(Mail.account_id)).all())
        detected = detected_auth_servers(s)
        return [_to_out(a, counts.get(a.id, 0), detected.get(a.id)) for a in accounts]


@router.post("/accounts/imap", response_model=AccountOut, status_code=201)
def add_imap_account(data: NewImapAccount, request: Request):
    server, address = data.server.strip(), data.address.strip()
    service = request.app.state.sync_service
    connector = ImapConnector(server, data.port, address, data.password, service.imap_client_factory)
    try:
        connector.check()
    except ConnectorError as e:
        raise HTTPException(400, str(e))

    with session(request.app.state.engine) as s:
        if s.exec(select(Account).where(Account.type == "imap", Account.address == address)).first():
            raise HTTPException(409, "Cette boîte est déjà connectée.")
        account = Account(type="imap", address=address, name=data.name or address,
                          config={"server": server, "port": data.port})
        s.add(account)
        s.commit()
        s.refresh(account)
        try:
            keychain.save(account.id, data.password)
        except keychain.KeychainError as e:
            s.delete(account)
            s.commit()
            raise HTTPException(500, str(e))
    service.start_in_background()  # first import right away
    return _to_out(account, 0)


@router.put("/accounts/{account_id}/auth-server", response_model=AccountOut)
def set_auth_server(account_id: int, choice: AuthServerChoice, request: Request):
    """The user confirms (or changes, or takes back) the server whose authentication
    results are trusted for this mailbox. Never set by the app on its own."""
    server = (choice.server or "").strip().lower() or None
    if server is not None and (len(server) > 255 or any(c.isspace() or c == ";" for c in server)):
        raise HTTPException(400, "Nom de serveur invalide.")
    with session(request.app.state.engine) as s:
        account = s.get(Account, account_id)
        if account is None:
            raise HTTPException(404, "Boîte introuvable.")
        account.auth_server = server
        s.add(account)
        s.commit()
        if server is not None:
            sort_mails(s, account_id, again=True)     # the table of services may now apply
        return _account_out(s, account)


@router.delete("/accounts/{account_id}", status_code=204)
def remove_account(account_id: int, request: Request):
    with session(request.app.state.engine) as s:
        account = s.get(Account, account_id)
        if account is None:
            raise HTTPException(404, "Boîte introuvable.")
        # What was put on its mails goes with them; the journal is append-only and stays.
        mail_ids = select(Mail.id).where(Mail.account_id == account_id)
        s.exec(delete(MailLabel).where(MailLabel.mail_id.in_(mail_ids)))
        s.exec(delete(Embedding).where(Embedding.mail_id.in_(mail_ids)))
        s.exec(delete(Mail).where(Mail.account_id == account_id))
        s.delete(account)
        s.commit()
    keychain.delete(account_id)
