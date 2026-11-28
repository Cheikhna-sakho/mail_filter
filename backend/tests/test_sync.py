import asyncio
import logging

import pytest
from sqlmodel import select

from app import config
from app.accounts.model import Account
from app.database.database import create_db_engine, session
from app.keychain import keychain
from app.labels.model import Label, MailLabel
from app.mails.model import Mail
from app.sorting.model import Decision
from app.sync.service import SyncService, sync_loop

from imapclient.exceptions import IMAPClientError

from .conftest import FakeImapServer, days_ago, make_mail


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


def file_under(engine, mail_id, name="Banque"):
    """What the user's work on a mail leaves: a validated label and a line of the journal."""
    with session(engine) as s:
        label = s.exec(select(Label).where(Label.name == name)).first() or Label(type="topic", name=name)
        s.add(label)
        s.commit()
        s.add(MailLabel(mail_id=mail_id, label_id=label.id, source="user", status="validated", validated_by="user"))
        s.add(Decision(mail_id=mail_id, label_type="topic", action="corrected", chosen_label_id=label.id))
        s.commit()
        return label.id


def user_work(engine):
    with session(engine) as s:
        return (sorted(s.exec(select(MailLabel.mail_id, MailLabel.label_id)).all()),
                sorted(s.exec(select(Decision.mail_id, Decision.chosen_label_id)).all()))


def test_labels_and_journal_survive_a_uidvalidity_change(engine, mailbox, client_factory):
    """The server renumbers the folder: the mail is the same mail, and what the user decided
    about it is still attached to it."""
    mailbox.add_mail("INBOX", make_mail(subject="relevé", message_id="<releve@banque.fr>"))
    mailbox.add_mail("INBOX", make_mail(subject="autre", message_id="<autre@x>"))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_account(account_id)
    labelled = next(m for m in mails(engine) if m.subject == "relevé")
    label_id = file_under(engine, labelled.id)
    before = user_work(engine)

    mailbox.change_uidvalidity("INBOX", 9)
    assert service.sync_account(account_id) == 0                     # found again, not new
    after = {m.subject: m for m in mails(engine)}
    assert len(after) == 2 and after["relevé"].id == labelled.id
    assert after["relevé"].provider_id.startswith("INBOX:9:") and not after["relevé"].reimport_pending
    assert user_work(engine) == before == ([(labelled.id, label_id)], [(labelled.id, label_id)])


def test_a_mail_without_message_id_is_found_again(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="sans identifiant", when=days_ago(3)))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_account(account_id)
    mail_id = mails(engine)[0].id
    file_under(engine, mail_id)
    mailbox.change_uidvalidity("INBOX", 9)
    service.sync_account(account_id)
    assert [m.id for m in mails(engine)] == [mail_id]
    assert user_work(engine)[0][0][0] == mail_id


def test_a_mail_gone_from_the_server_keeps_the_user_work(engine, mailbox, client_factory):
    """After a re-import, a mail that is no longer on the server is removed, unless it
    carries a label or a line of the journal."""
    mailbox.add_mail("INBOX", make_mail(subject="rangé", message_id="<1@x>"))
    mailbox.add_mail("INBOX", make_mail(subject="jamais touché", message_id="<2@x>"))
    mailbox.add_mail("INBOX", make_mail(subject="reste", message_id="<3@x>"))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_account(account_id)
    filed = next(m for m in mails(engine) if m.subject == "rangé")
    file_under(engine, filed.id)
    messages = mailbox.folders["INBOX"]["messages"]
    mailbox.folders["INBOX"]["messages"] = {u: v for u, v in messages.items() if u == 3}
    mailbox.change_uidvalidity("INBOX", 9)
    service.sync_account(account_id)
    left = mails(engine)
    assert sorted(m.subject for m in left) == ["rangé", "reste"]
    assert not any(m.reimport_pending for m in left)
    assert user_work(engine)[0][0][0] == filed.id


def test_an_interrupted_reimport_resumes_without_duplicate(engine, mailbox, client_factory, monkeypatch):
    """The connection drops in the middle of a re-import: the next sync finishes it, and the
    mail that had not been read again yet still has its label."""
    monkeypatch.setattr(config, "FETCH_BATCH_SIZE", 1)
    mailbox.add_mail("INBOX", make_mail(subject="un", message_id="<1@x>"))
    mailbox.add_mail("INBOX", make_mail(subject="deux", message_id="<2@x>"))
    account_id = create_account(engine)
    SyncService(engine, client_factory).sync_account(account_id)
    second = next(m for m in mails(engine) if m.subject == "deux")
    file_under(engine, second.id)
    mailbox.change_uidvalidity("INBOX", 9)

    def dropping_factory(server, port):
        client = client_factory(server, port)
        real_fetch, calls = client.fetch, []

        def fetch(uids, items):
            calls.append(1)
            if len(calls) > 2:                       # the first mail is read, then the line drops
                raise IMAPClientError("connection lost")
            return real_fetch(uids, items)
        client.fetch = fetch
        return client

    SyncService(engine, dropping_factory).sync_account(account_id)
    assert account(engine, account_id).status == "error"
    assert sorted(m.subject for m in mails(engine)) == ["deux", "un"]          # nothing lost meanwhile
    SyncService(engine, client_factory).sync_account(account_id)
    after = mails(engine)
    assert sorted(m.subject for m in after) == ["deux", "un"]
    assert all(m.provider_id.startswith("INBOX:9:") and not m.reimport_pending for m in after)
    assert user_work(engine)[0][0][0] == second.id == next(m.id for m in after if m.subject == "deux")


def test_signals_are_read_again_for_mails_imported_before(engine, mailbox, client_factory):
    """A database of milestone 1: its mails have no header signals. The next sync reads
    their signal headers on the server, once."""
    mailbox.add_mail("INBOX", make_mail(subject="lettre", sender="info@banque.fr", message_id="<1@x>", headers=[
        ("Authentication-Results", "mx.exemple.fr; dmarc=pass header.from=banque.fr"),
        ("List-Unsubscribe", "<mailto:stop@banque.fr>")]))
    mailbox.add_mail("INBOX", make_mail(subject="simple", message_id="<2@x>"))
    mailbox.add_mail("INBOX", make_mail(subject="supprimé depuis", message_id="<3@x>"))
    account_id = create_account(engine)
    service = SyncService(engine, client_factory)
    service.sync_account(account_id)
    with session(engine) as s:                       # as if imported before the columns existed
        for m in s.exec(select(Mail)).all():
            m.list_unsubscribe = m.sender_auth = m.auth_server = None
            s.add(m)
        s.commit()
    del mailbox.folders["INBOX"]["messages"][3]

    assert service.sync_account(account_id) == 0
    found = {m.subject: (m.list_unsubscribe, m.sender_auth, m.auth_server) for m in mails(engine)}
    assert found == {"lettre": (True, "dmarc", "mx.exemple.fr"), "simple": (False, "none", ""),
                     "supprimé depuis": (False, "none", "")}
    assert mailbox.modifications == []
    connections = mailbox.connections
    service.sync_account(account_id)                 # nothing left to read: no second connection
    assert mailbox.connections == connections + 1


def test_new_mails_get_their_signals_at_import(engine, mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(headers=[("List-Unsubscribe", "<https://lettre.fr/stop>")]))
    account_id = create_account(engine)
    SyncService(engine, client_factory).sync_account(account_id)
    assert mails(engine)[0].list_unsubscribe is True and mails(engine)[0].sender_auth == "none"
    assert mailbox.connections == 1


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
