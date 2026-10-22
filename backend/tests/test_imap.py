import pytest

from app import config
from app.connectors.imap.connector import ImapConnector
from app.connectors.type import ConnectorError
from app.sync.service import import_start_date

from .conftest import FakeImapServer, days_ago, make_mail


@pytest.fixture
def mailbox(servers):
    s = FakeImapServer()
    s.add_folder("INBOX")
    s.add_folder("Factures")
    s.add_folder("Clients/Dupont")
    s.add_folder("[Gmail]/Messages envoyés", flags=(b"\\HasNoChildren", b"\\Sent"))
    s.add_folder("[Gmail]/Tous les messages", flags=(b"\\All",))
    s.add_folder("Corbeille")
    s.add_folder("Spam")
    s.add_folder("INBOX/Brouillons")
    s.add_folder("[Gmail]", flags=(b"\\Noselect",))
    servers["imap.exemple.fr"] = s
    return s


def connector(client_factory, password="secret"):
    return ImapConnector("imap.exemple.fr", 993, "moi@exemple.fr", password, client_factory)


def all_mails(c, cursor):
    batches = list(c.new_mails(cursor, import_start_date()))
    for batch in batches:
        cursor[batch.folder] = batch.folder_cursor
    return batches, [m for batch in batches for m in batch.mails]


def test_system_folders_excluded(mailbox, client_factory):
    assert connector(client_factory).list_folders() == ["INBOX", "Factures", "Clients/Dupont"]


def test_wrong_password(mailbox, client_factory):
    with pytest.raises(ConnectorError, match="mot de passe"):
        connector(client_factory, "faux").check()


def test_unreachable_server(client_factory):
    with pytest.raises(ConnectorError, match="injoignable"):
        connector(client_factory).check()


def test_initial_import_limited_to_the_last_months(mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="récent"), days_ago(10))
    mailbox.add_mail("INBOX", make_mail(subject="trop vieux"), days_ago(30 * config.INITIAL_IMPORT_MONTHS + 20))
    mailbox.add_mail("Factures", make_mail(subject="facture"), days_ago(40))
    mailbox.add_mail("Corbeille", make_mail(subject="supprimé"), days_ago(2))
    _, mails = all_mails(connector(client_factory), {})
    assert sorted(m.provider_id for m in mails) == ["Factures:1:1", "INBOX:1:1"]


def test_incremental_only_the_new_ones(mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="un"))
    mailbox.add_mail("INBOX", make_mail(subject="deux"))
    c, cursor = connector(client_factory), {}
    _, first = all_mails(c, cursor)
    assert len(first) == 2
    assert cursor["INBOX"] == {"uidvalidity": 1, "last_uid": 2}

    # Nothing new: "3:*" still returns UID 2 on the server side, it must be ignored
    _, nothing = all_mails(c, cursor)
    assert nothing == []

    mailbox.add_mail("INBOX", make_mail(subject="trois"))
    _, new = all_mails(c, cursor)
    assert [m.provider_id for m in new] == ["INBOX:1:3"]


def test_uidvalidity_changed_reimports_everything(mailbox, client_factory):
    mailbox.add_mail("INBOX", make_mail(subject="un"))
    mailbox.add_mail("INBOX", make_mail(subject="deux"))
    c, cursor = connector(client_factory), {}
    all_mails(c, cursor)
    mailbox.change_uidvalidity("INBOX", 7)
    batches, mails = all_mails(c, cursor)
    inbox_batches = [b for b in batches if b.folder == "INBOX"]
    assert inbox_batches[0].reset is True
    assert sorted(m.provider_id for m in mails) == ["INBOX:7:101", "INBOX:7:102"]
    assert cursor["INBOX"]["uidvalidity"] == 7


def test_large_mail_header_only(mailbox, client_factory, monkeypatch):
    monkeypatch.setattr(config, "MAX_MESSAGE_SIZE", 500)
    mailbox.add_mail("INBOX", make_mail(subject="petit"))
    mailbox.add_mail("INBOX", make_mail(subject="gros", body="x" * 2000))
    _, mails = all_mails(connector(client_factory), {})
    large = [m for m in mails if b"gros" in m.content][0]
    assert b"xxxx" not in large.content
    assert "BODY.PEEK[HEADER]" in mailbox.fetched_items


def test_batches_of_limited_size(mailbox, client_factory, monkeypatch):
    monkeypatch.setattr(config, "FETCH_BATCH_SIZE", 3)
    for i in range(7):
        mailbox.add_mail("INBOX", make_mail(subject=f"m{i}"))
    batches, mails = all_mails(connector(client_factory), {})
    assert [len(b.mails) for b in batches if b.folder == "INBOX"] == [3, 3, 1]
    assert len(mails) == 7
