"""/accounts routes: list, connect and remove a mailbox."""

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import func
from sqlmodel import delete, select

from app.connectors.imap.connector import ImapConnector
from app.connectors.type import ConnectorError
from app.database.database import session
from app.keychain import keychain
from app.mails.model import Mail

from .model import Account
from .type import AccountOut, NewImapAccount

router = APIRouter(tags=["accounts"])


def _to_out(account: Account, mail_count: int) -> AccountOut:
    return AccountOut(id=account.id, type=account.type, address=account.address, name=account.name,
                      server=account.config.get("server"), status=account.status, error=account.error,
                      last_sync=account.last_sync, mail_count=mail_count)


@router.get("/accounts", response_model=list[AccountOut])
def list_accounts(request: Request):
    with session(request.app.state.engine) as s:
        accounts = s.exec(select(Account).order_by(Account.id)).all()
        counts = dict(s.exec(select(Mail.account_id, func.count(Mail.id)).group_by(Mail.account_id)).all())
        return [_to_out(a, counts.get(a.id, 0)) for a in accounts]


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


@router.delete("/accounts/{account_id}", status_code=204)
def remove_account(account_id: int, request: Request):
    with session(request.app.state.engine) as s:
        account = s.get(Account, account_id)
        if account is None:
            raise HTTPException(404, "Boîte introuvable.")
        s.exec(delete(Mail).where(Mail.account_id == account_id))
        s.delete(account)
        s.commit()
    keychain.delete(account_id)
