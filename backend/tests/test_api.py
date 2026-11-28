import pytest
from fastapi.testclient import TestClient

from app import config
from app.application import create_app

from .conftest import FakeImapServer, days_ago, make_mail


@pytest.fixture
def mailboxes(servers):
    for host in ("imap.orange.fr", "imap.free.fr"):
        s = FakeImapServer(password=f"mdp-{host}")
        s.add_folder("INBOX")
        servers[host] = s
    return servers


@pytest.fixture
def client(tmp_path, client_factory):
    app = create_app(tmp_path / "app.db", client_factory, background_sync=False)
    service = app.state.sync_service
    service.start_in_background = service.sync_all   # synchronous in tests
    with TestClient(app) as c:
        c.db_path = tmp_path / "app.db"
        yield c


def add(client, host, address):
    return client.post("/accounts/imap", json={"server": host, "address": address, "password": f"mdp-{host}"})


def test_add_account_and_import(client, mailboxes, memory_keychain):
    mailboxes["imap.orange.fr"].add_mail("INBOX", make_mail(subject="Bienvenue", when=days_ago(3)))
    r = add(client, "imap.orange.fr", "moi@orange.fr")
    assert r.status_code == 201, r.text
    account_id = r.json()["id"]
    accounts = client.get("/accounts").json()
    assert accounts[0]["status"] == "ok" and accounts[0]["mail_count"] == 1
    assert accounts[0]["server"] == "imap.orange.fr"
    assert "password" not in accounts[0]
    assert memory_keychain.secrets[(config.KEYCHAIN_SERVICE, f"account-{account_id}")] == "mdp-imap.orange.fr"


def test_password_never_in_the_database(client, mailboxes):
    add(client, "imap.orange.fr", "moi@orange.fr")
    assert b"mdp-imap.orange.fr" not in client.db_path.read_bytes()


def test_add_refused_if_connection_fails(client, mailboxes):
    r = client.post("/accounts/imap", json={"server": "imap.orange.fr", "address": "moi@orange.fr",
                                            "password": "faux"})
    assert r.status_code == 400 and "mot de passe" in r.json()["detail"]
    r = client.post("/accounts/imap", json={"server": "imap.inconnu.fr", "address": "moi@inconnu.fr",
                                            "password": "x"})
    assert r.status_code == 400
    assert client.get("/accounts").json() == []


def test_account_already_connected(client, mailboxes):
    add(client, "imap.orange.fr", "moi@orange.fr")
    assert add(client, "imap.orange.fr", "moi@orange.fr").status_code == 409


AUTH = "Authentication-Results"


def test_auth_server_is_detected_but_only_trusted_once_confirmed(client, mailboxes):
    """DECISIONS.md, 9: the app shows the server name it sees most often, the user confirms
    it. Nothing is trusted before, and the app never confirms by itself."""
    box = mailboxes["imap.orange.fr"]
    for n in range(3):
        box.add_mail("INBOX", make_mail(subject=f"m{n}", headers=[(AUTH, "mx.orange.fr; dmarc=pass")]))
    box.add_mail("INBOX", make_mail(subject="autre", headers=[(AUTH, "mx.ailleurs.example; dmarc=pass")]))
    box.add_mail("INBOX", make_mail(subject="sans nom", headers=[(AUTH, "spf=pass smtp.mailfrom=x.fr")]))
    box.add_mail("INBOX", make_mail(subject="sans en-tête"))
    account_id = add(client, "imap.orange.fr", "moi@orange.fr").json()["id"]
    a = client.get("/accounts").json()[0]
    assert a["auth_server"] is None
    assert (a["auth_server_detected"], a["auth_server_detected_mails"], a["auth_server_mails"]) == ("mx.orange.fr", 3, 5)

    r = client.put(f"/accounts/{account_id}/auth-server", json={"server": " MX.Orange.fr "})
    assert r.status_code == 200 and r.json()["auth_server"] == "mx.orange.fr"
    assert client.get("/accounts").json()[0]["auth_server"] == "mx.orange.fr"
    client.post("/sync")                                             # a sync does not undo the choice
    assert client.get("/accounts").json()[0]["auth_server"] == "mx.orange.fr"
    assert client.put(f"/accounts/{account_id}/auth-server", json={"server": None}).json()["auth_server"] is None
    assert client.put(f"/accounts/{account_id}/auth-server", json={"server": "a b"}).status_code == 400
    assert client.put("/accounts/999/auth-server", json={"server": "x"}).status_code == 404


def test_no_server_name_nothing_to_confirm(client, mailboxes):
    mailboxes["imap.orange.fr"].add_mail("INBOX", make_mail(headers=[(AUTH, "spf=pass smtp.mailfrom=x.fr")]))
    add(client, "imap.orange.fr", "moi@orange.fr")
    a = client.get("/accounts").json()[0]
    assert a["auth_server_detected"] is None and a["auth_server_mails"] == 1


def test_date_view_two_mailboxes_without_duplicate(client, mailboxes):
    orange, free = mailboxes["imap.orange.fr"], mailboxes["imap.free.fr"]
    orange.add_mail("INBOX", make_mail(subject="ancien", message_id="<a@x>", when=days_ago(20)))
    orange.add_mail("INBOX", make_mail(subject="partagé", message_id="<commun@x>", when=days_ago(5)))
    free.add_mail("INBOX", make_mail(subject="partagé", message_id="<commun@x>", when=days_ago(5)))
    free.add_mail("INBOX", make_mail(subject="récent", message_id="<b@x>", when=days_ago(1)))
    free.add_mail("INBOX", make_mail(subject="sans id 1", when=days_ago(2)))
    free.add_mail("INBOX", make_mail(subject="sans id 2", when=days_ago(3)))
    add(client, "imap.orange.fr", "moi@orange.fr")
    add(client, "imap.free.fr", "moi@free.fr")
    page = client.get("/mails", params={"view": "date"}).json()
    assert [m["subject"] for m in page["mails"]] == ["récent", "sans id 1", "sans id 2", "partagé", "ancien"]
    assert page["total"] == 5
    assert {m["account"] for m in page["mails"]} == {"moi@orange.fr", "moi@free.fr"}


@pytest.mark.parametrize("labelled", [True, False])
def test_a_mail_moved_during_a_reimport_is_shown_once(client, mailboxes, labelled):
    """DECISIONS.md, 10: the server renumbers INBOX while the mail has been moved to another
    folder. It comes back as a new row from that folder; the list still shows it once, and
    it is the row that carries the label when there is one."""
    from sqlmodel import select

    from app.database.database import session
    from app.labels.model import Label, MailLabel
    from app.mails.model import Mail

    box = mailboxes["imap.orange.fr"]
    box.add_folder("Archives")
    moved = make_mail(subject="déplacé", message_id="<deplace@x>", when=days_ago(2))
    box.add_mail("INBOX", moved, when=days_ago(2))
    box.add_mail("INBOX", make_mail(subject="reste", message_id="<reste@x>", when=days_ago(3)), when=days_ago(3))
    add(client, "imap.orange.fr", "moi@orange.fr")
    engine = client.app.state.engine
    with session(engine) as s:
        first_id = s.exec(select(Mail.id).where(Mail.subject == "déplacé")).one()
        if labelled:
            label = Label(type="topic", name="Banque")
            s.add(label)
            s.commit()
            s.add(MailLabel(mail_id=first_id, label_id=label.id, source="user", status="validated", validated_by="user"))
            s.commit()

    del box.folders["INBOX"]["messages"][1]
    box.add_mail("Archives", moved, when=days_ago(2))
    box.change_uidvalidity("INBOX", 9)
    client.post("/sync")

    page = client.get("/mails").json()
    assert [m["subject"] for m in page["mails"]] == ["déplacé", "reste"] and page["total"] == 2
    with session(engine) as s:
        rows = s.exec(select(Mail.id).where(Mail.message_id == "<deplace@x>")).all()
    assert len(rows) == (2 if labelled else 1)                        # the labelled row is kept
    if labelled:
        assert page["mails"][0]["id"] == first_id == min(rows)        # and it is the one shown


def test_search_and_pagination(client, mailboxes, monkeypatch):
    monkeypatch.setattr(config, "PAGE_SIZE", 2)
    b = mailboxes["imap.orange.fr"]
    for i in range(5):
        b.add_mail("INBOX", make_mail(subject=f"Facture {i}", when=days_ago(i + 1)))
    b.add_mail("INBOX", make_mail(subject="Réunion", body="ordre du jour", when=days_ago(10)))
    add(client, "imap.orange.fr", "moi@orange.fr")
    p1 = client.get("/mails", params={"q": "facture"}).json()
    assert p1["total"] == 5 and len(p1["mails"]) == 2 and p1["mails"][0]["subject"] == "Facture 0"
    p3 = client.get("/mails", params={"q": "facture", "page": 3}).json()
    assert [m["subject"] for m in p3["mails"]] == ["Facture 4"]
    assert client.get("/mails", params={"q": "ordre du jour"}).json()["total"] == 1


def test_other_views_not_available_yet(client):
    assert client.get("/mails", params={"view": "contact"}).status_code == 400


def test_remove_an_account(client, mailboxes, memory_keychain):
    mailboxes["imap.orange.fr"].add_mail("INBOX", make_mail())
    account_id = add(client, "imap.orange.fr", "moi@orange.fr").json()["id"]
    assert client.delete(f"/accounts/{account_id}").status_code == 204
    assert client.get("/accounts").json() == []
    assert client.get("/mails").json()["total"] == 0
    assert memory_keychain.secrets == {}
    assert client.delete(f"/accounts/{account_id}").status_code == 404


def test_sync_button(client, mailboxes):
    b = mailboxes["imap.orange.fr"]
    add(client, "imap.orange.fr", "moi@orange.fr")
    b.add_mail("INBOX", make_mail(subject="tout neuf"))
    assert client.post("/sync").status_code == 202
    status = client.get("/sync/status").json()
    assert status["running"] is False and status["new_mails"] == 1
    assert client.get("/mails").json()["mails"][0]["subject"] == "tout neuf"
    assert b.modifications == []


def test_confirming_the_server_sorts_the_mails_it_was_holding_back(client, mailboxes, monkeypatch):
    """Until the server is confirmed the table of services proposes nothing for the
    mailbox; confirming it looks at the mails again."""
    from sqlmodel import select

    from app.database.database import session
    from app.labels import defaults
    from app.labels.model import Label, MailLabel
    from app.sorting.model import Decision

    monkeypatch.setattr(defaults, "service_domains", lambda: {"banque.fr": "bank"})
    engine = client.app.state.engine
    with session(engine) as s:
        s.add(Label(type="topic", name="Banque", default_key="bank"))
        s.commit()
    mailboxes["imap.orange.fr"].add_mail("INBOX", make_mail(sender="info@banque.fr",
                                                            headers=[(AUTH, "mx.orange.fr; dmarc=pass")]))
    account_id = add(client, "imap.orange.fr", "moi@orange.fr").json()["id"]
    with session(engine) as s:
        assert s.exec(select(MailLabel)).all() == []
        assert [d.reason for d in s.exec(select(Decision)).all()] == ["auth_server_not_confirmed"]
    client.put(f"/accounts/{account_id}/auth-server", json={"server": "mx.orange.fr"})
    with session(engine) as s:
        assert [(m.source, m.status) for m in s.exec(select(MailLabel)).all()] == [("domain_table", "proposed")]
        assert [d.action for d in s.exec(select(Decision).order_by(Decision.id)).all()] == ["withheld", "proposed"]
