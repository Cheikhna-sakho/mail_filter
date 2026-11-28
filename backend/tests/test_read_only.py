"""Rule #1: no modification on the server side. These tests fail if a connector writes."""

import inspect

import pytest

from app.connectors.imap import client as client_module
from app.connectors.imap import connector as connector_module
from app.connectors.imap.client import ReadOnlyClient, ReadOnlyError
from app.connectors.imap.connector import ImapConnector
from app.sync.service import import_start_date

from .conftest import FakeImapClient, FakeImapServer, make_mail

WRITE_METHODS = ["move", "copy", "delete_messages", "expunge", "uid_expunge", "add_flags", "set_flags",
                 "remove_flags", "add_gmail_labels", "set_gmail_labels", "remove_gmail_labels",
                 "append", "create_folder", "delete_folder", "rename_folder", "subscribe_folder"]


@pytest.fixture
def server():
    s = FakeImapServer()
    s.add_folder("INBOX")
    s.add_folder("Factures")
    for i in range(5):
        s.add_mail("INBOX", make_mail(subject=f"mail {i}"))
    s.add_mail("Factures", make_mail(subject="facture"))
    return s


def test_full_sync_modifies_nothing(server):
    c = ImapConnector("h", 993, "moi@exemple.fr", "secret", lambda h, p: FakeImapClient(server))
    cursor = {}
    for _ in range(2):  # initial import then incremental
        for batch in c.new_mails(cursor, import_start_date()):
            cursor[batch.folder] = batch.folder_cursor
    assert server.modifications == []
    assert server.selections and all(readonly for _, readonly in server.selections)
    assert all(e.upper().startswith(("BODY.PEEK", "RFC822.SIZE", "INTERNALDATE")) for e in server.fetched_items)


def test_reading_the_signal_headers_again_modifies_nothing(server):
    """The headers of mails already imported are read with BODY.PEEK, in folders opened
    read-only: nothing is marked as read."""
    server.add_mail("INBOX", make_mail(subject="lettre", headers=[("List-Unsubscribe", "<mailto:stop@lettre.fr>")]))
    c = ImapConnector("h", 993, "moi@exemple.fr", "secret", lambda h, p: FakeImapClient(server))
    ids = [m.provider_id for batch in c.new_mails({}, import_start_date()) for m in batch.mails]
    server.selections.clear(), server.fetched_items.clear()
    headers = c.signal_headers(ids)
    assert set(headers) == set(ids)
    assert sum(b"List-Unsubscribe" in h for h in headers.values()) == 1
    assert all(b"Subject" not in h for h in headers.values())          # these headers only
    assert server.modifications == []
    assert server.selections and all(readonly for _, readonly in server.selections)
    assert server.fetched_items and all(e.upper().startswith("BODY.PEEK[HEADER.FIELDS") for e in server.fetched_items)


@pytest.mark.parametrize("method", WRITE_METHODS)
def test_write_methods_blocked(server, method):
    client = ReadOnlyClient(FakeImapClient(server))
    with pytest.raises(ReadOnlyError):
        getattr(client, method)([1])
    assert server.modifications == []


@pytest.mark.parametrize("item", ["BODY[]", "RFC822", "BODY[TEXT]", "BODY[HEADER]",
                                  "BODY[HEADER.FIELDS (FROM LIST-UNSUBSCRIBE AUTHENTICATION-RESULTS)]"])
def test_read_without_peek_blocked(server, item):
    client = ReadOnlyClient(FakeImapClient(server))
    client.select_folder("INBOX")
    with pytest.raises(ReadOnlyError):
        client.fetch([1], [item])
    assert server.modifications == []


def test_select_always_read_only(server):
    ReadOnlyClient(FakeImapClient(server)).select_folder("INBOX")
    assert server.selections == [("INBOX", True)]


def test_connector_only_uses_the_protected_client():
    """The connector must never call the raw IMAP client, only ReadOnlyClient."""
    source = inspect.getsource(ImapConnector)
    assert "ReadOnlyClient(self._client_factory(" in source
    for module in (client_module, connector_module):
        assert "readonly=False" not in inspect.getsource(module)
