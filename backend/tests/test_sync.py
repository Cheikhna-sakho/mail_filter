import asyncio
import logging

import pytest
from sqlmodel import select

from app import config
from app.accounts.model import Account
from app.database.database import create_db_engine, session
from app.keychain import keychain
from app.mails.model import Mail
from app.sync.service import SyncService, sync_loop

from .conftest import FakeImapServer, make_mail


@pytest.fixture
def engine(tmp_path):
    return create_db_engine(tmp_path / "test.db")


@pytest.fixture
def mailbox(servers):
    s = FakeImapServer()
    s.add_folder("INBOX")
    s.add_folder("Factures")
    servers["imap.exemple.fr"] = s
    return s


def create_account(engine, address="moi@exemple.fr", server="imap.exemple.fr", password="secret"):
    with session(engine) as s:
        a = Account(type="imap", address=address, name=address, config={"server": server, "port": 993})
        s.add(a)
        s.commit()
        s.refresh(a)
    keychain.save(a.id, password)
    return a.id


def mails(engine):
    with session(engine) as s:
        return s.exec(select(Mail).order_by(Mail.id)).all()


def account(engine, account_id):
    with session(engine) as s:
        return s.get(Account, account_id)


def test_import_then_no_duplicate(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="Bonjour", message_id="<1@x>"))
    mailbox.add_mail("Factures", make_mail(subject="Facture", message_id="<2@x>"))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    assert service.sync_account(account_id) == 2
    assert service.sync_account(account_id) == 0
    m = mails(engine)
    assert [(x.subject, x.source_folder) for x in m] == [("Bonjour", "INBOX"), ("Facture", "Factures")]
    a = account(engine, account_id)
    assert a.status == "ok" and a.last_sync is not None
    assert a.cursor["INBOX"]["last_uid"] == 1


def test_new_mail_on_the_next_cycle(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="ancien"))
    create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_all()
    mailbox.add_mail("INBOX", make_mail(subject="nouveau"))
    status = service.sync_all()
    assert status["new_mails"] == 1 and status["running"] is False
    assert [x.subject for x in mails(engine)] == ["ancien", "nouveau"]


def test_uidvalidity_changed_without_duplicate(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="un"))
    mailbox.add_mail("INBOX", make_mail(subject="deux"))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_account(account_id)
    mailbox.change_uidvalidity("INBOX", 9)
    service.sync_account(account_id)
    m = mails(engine)
    assert sorted(x.subject for x in m) == ["deux", "un"]
    assert all(x.provider_id.startswith("INBOX:9:") for x in m)


def test_one_account_error_does_not_stop_the_others(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="ok"))
    bad = create_account(engine, address="autre@exemple.fr", password="perime")
    good = create_account(engine)
    status = SyncService(engine, client_factory).sync_all()
    assert status["errors"] == 1 and status["new_mails"] == 1
    a = account(engine, bad)
    assert a.status == "error" and "mot de passe" in a.error
    assert account(engine, good).status == "ok"


def test_password_missing_from_the_keychain(engine, mailbox, client_factory, memory_keychain):
    account_id = create_account(engine)
    memory_keychain.secrets.clear()
    SyncService(engine, client_factory).sync_account(account_id)
    a = account(engine, account_id)
    assert a.status == "error" and "trousseau" in a.error


def test_no_mail_content_in_the_logs(engine, mailbox, client_factory, caplog):
    mailbox.add_mail("INBOX", make_mail(subject="Objet-Confidentiel", sender="Secret <secret@banque.fr>",
                                        body="Corps-Confidentiel"))
    create_account(engine, password="secret")
    create_account(engine, address="x@exemple.fr", password="mauvais")
    with caplog.at_level(logging.DEBUG):
        SyncService(engine, client_factory).sync_all()
    logs = caplog.text
    for forbidden in ("Objet-Confidentiel", "Corps-Confidentiel", "secret@banque.fr", "mauvais"):
        assert forbidden not in logs


def test_background_loop_makes_a_new_mail_appear(engine, mailbox, client_factory):
    """Sped-up equivalent of "a new mail shows up in less than 5 minutes"."""
    create_account(engine)
    service = SyncService(engine, client_factory)

    async def scenario():
        task = asyncio.create_task(sync_loop(service, interval_s=0.05))
        await asyncio.sleep(0.1)                     # first cycle: empty mailbox
        mailbox.add_mail("INBOX", make_mail(subject="arrivé pendant la boucle"))
        for _ in range(100):                         # waits at most ~2 s for the next cycle
            if mails(engine):
                break
            await asyncio.sleep(0.02)
        task.cancel()

    asyncio.run(scenario())
    assert [x.subject for x in mails(engine)] == ["arrivé pendant la boucle"]
    assert mailbox.connections >= 2
    assert mailbox.modifications == []


def test_default_interval_is_5_minutes():
    assert config.SYNC_INTERVAL_S <= 5 * 60
