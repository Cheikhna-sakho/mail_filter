"""The routes of milestone 3: labels, contact rules, import of the existing folders, the
"to sort" list, the user's decisions and the journal. Fake IMAP server, no network."""

import pytest
from fastapi.testclient import TestClient

from app.application import create_app
from app.labels import defaults

from .conftest import FakeImapServer, days_ago, make_mail

SERVER = "mx.exemple.fr"
AUTH_OK = ("Authentication-Results", f"{SERVER}; dmarc=pass")
UNSUBSCRIBE = ("List-Unsubscribe", "<mailto:stop@go.example>")


@pytest.fixture(autouse=True)
def reviewed_table(monkeypatch):
    monkeypatch.setattr(defaults, "service_domains", lambda: {"banque.fr": "bank", "ameli.fr": "health"})


@pytest.fixture
def box(servers):
    s = FakeImapServer()
    for folder in ("INBOX", "Famille", "Factures", "Divers"):
        s.add_folder(folder)
    servers["imap.exemple.fr"] = s
    return s


@pytest.fixture
def client(tmp_path, client_factory, box):
    app = create_app(tmp_path / "app.db", client_factory, background_sync=False)
    service = app.state.sync_service
    service.start_in_background = service.sync_all   # synchronous in tests
    with TestClient(app) as c:
        yield c


def connect(client):
    r = client.post("/accounts/imap", json={"server": "imap.exemple.fr", "address": "moi@exemple.fr",
                                            "password": "secret"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def mail_id(client, subject):
    return next(m["id"] for m in client.get("/mails", params={"q": subject}).json()["mails"])


def journal(client, subject):
    rows = client.get("/decisions", params={"mail_id": mail_id(client, subject)}).json()["decisions"]
    return [(d["action"], d["source"], d["predicted_label"], d["chosen_label"]) for d in rows]


def to_sort(client):
    return {m["subject"]: [(x["label"], x["source"], x["detail"], x["confidence"]) for x in m["suggestions"]]
            for m in client.get("/to-sort").json()["mails"]}


# ---------------------------------------------------------------- labels

def test_create_rename_and_delete_a_label(client):
    r = client.post("/labels", json={"type": "topic", "name": "  Candidatures  "})
    assert r.status_code == 201 and r.json()["name"] == "Candidatures" and r.json()["mode"] == "suggestion"
    label_id = r.json()["id"]
    assert client.post("/labels", json={"type": "topic", "name": "candidatures"}).status_code == 409
    assert client.post("/labels", json={"type": "contact", "name": "Candidatures"}).status_code == 201
    assert client.post("/labels", json={"type": "dossier", "name": "X"}).status_code == 422
    assert client.patch(f"/labels/{label_id}", json={"name": "Emploi"}).json()["name"] == "Emploi"
    assert client.patch("/labels/999", json={"name": "X"}).status_code == 404
    assert sorted(l["name"] for l in client.get("/labels").json()) == ["Candidatures", "Emploi"]
    assert client.delete(f"/labels/{label_id}").status_code == 204
    assert [l["name"] for l in client.get("/labels").json()] == ["Candidatures"]


def test_the_mode_of_a_label_cannot_be_set_by_hand(client):
    """A label goes to automatic mode on its results (milestone 4), not on request."""
    label_id = client.post("/labels", json={"type": "topic", "name": "Banque"}).json()["id"]
    client.patch(f"/labels/{label_id}", json={"name": "Banque", "mode": "auto"})
    assert client.get("/labels").json()[0]["mode"] == "suggestion"


def test_default_labels_listed_with_what_exists(client):
    listed = client.get("/labels/defaults").json()
    assert [d["name"] for d in listed] == list(defaults.DEFAULT_LABELS.values()) and len(listed) == 9
    assert all(d["label_id"] is None for d in listed)
    client.post("/onboarding", json={"defaults": [{"key": "bank", "name": "Mes comptes"}]})
    bank = next(d for d in client.get("/labels/defaults").json() if d["key"] == "bank")
    assert bank["label_name"] == "Mes comptes" and bank["label_id"] is not None


# ---------------------------------------------------------------- contact rules

def test_a_new_rule_files_the_mails_already_imported(client, box):
    box.add_mail("INBOX", make_mail(subject="Dimanche", sender="Alice <alice@famille.example>"))
    box.add_mail("INBOX", make_mail(subject="Autre", sender="bob@famille.example"))
    connect(client)
    family = client.post("/labels", json={"type": "contact", "name": "Famille"}).json()["id"]
    r = client.post("/contact-rules", json={"label_id": family, "kind": "address", "value": " Alice@Famille.example "})
    assert r.status_code == 201, r.text
    assert (r.json()["value"], r.json()["filed_mails"]) == ("alice@famille.example", 1)
    assert r.json()["next_offer"] == {"label_id": family, "kind": "domain", "value": "famille.example"}
    assert journal(client, "Dimanche") == [("auto_filed", "rule", "Famille", None)]
    r = client.post("/contact-rules", json=r.json()["next_offer"])
    assert r.json()["filed_mails"] == 1 and r.json()["next_offer"] is None
    assert [(x["kind"], x["label"]) for x in client.get("/contact-rules").json()] == [("address", "Famille"),
                                                                                     ("domain", "Famille")]
    assert client.get("/labels").json()[0]["rules"] == 2 and client.get("/labels").json()[0]["validated_mails"] == 2


def test_rules_that_are_refused(client):
    topic = client.post("/labels", json={"type": "topic", "name": "Banque"}).json()["id"]
    contact = client.post("/labels", json={"type": "contact", "name": "Famille"}).json()["id"]
    post = lambda **data: client.post("/contact-rules", json=data)   # noqa: E731
    assert "contact" in post(label_id=topic, kind="address", value="a@b.fr").json()["detail"]
    assert "grand public" in post(label_id=contact, kind="domain", value="gmail.com").json()["detail"]
    assert post(label_id=contact, kind="address", value="pas une adresse").status_code == 400
    assert post(label_id=999, kind="address", value="a@b.fr").status_code == 404
    assert post(label_id=contact, kind="address", value="a@b.fr").status_code == 201
    assert post(label_id=contact, kind="address", value="A@B.fr").status_code == 409
    rule_id = client.get("/contact-rules").json()[0]["id"]
    assert client.delete(f"/contact-rules/{rule_id}").status_code == 204
    assert client.get("/contact-rules").json() == []


# ---------------------------------------------------------------- welcome screen

def test_existing_folders_are_offered_without_the_inbox(client, box):
    box.add_mail("INBOX", make_mail(subject="a"))
    for n in range(3):
        box.add_mail("Famille", make_mail(subject=f"f{n}"))
    box.add_mail("Factures", make_mail(subject="facture"))
    account_id = connect(client)
    assert [(f["folder"], f["mail_count"], f["account_id"], f["label_id"]) for f in client.get("/folders").json()] == [
        ("Famille", 3, account_id, None), ("Factures", 1, account_id, None)]


def test_onboarding_imports_folders_and_creates_default_labels(client, box):
    box.add_mail("Famille", make_mail(subject="Noël", sender="alice@famille.example", message_id="<noel@x>"))
    box.add_mail("Factures", make_mail(subject="Facture de mars"))
    box.add_mail("Divers", make_mail(subject="Vieux"))
    box.add_mail("INBOX", make_mail(subject="Re: Noël", sender="bob@ailleurs.example", in_reply_to="<noel@x>"))
    box.add_mail("INBOX", make_mail(subject="La lettre", headers=[UNSUBSCRIBE]))
    account_id = connect(client)
    r = client.post("/onboarding", json={
        "folders": [{"account_id": account_id, "folder": "Famille", "type": "contact", "name": "Famille"},
                    {"account_id": account_id, "folder": "Factures", "type": "topic", "name": "Factures"}],
        "defaults": [{"key": "invoices"}, {"key": "newsletters"}, {"key": "bank", "name": "Mes comptes"}]})
    assert r.status_code == 200, r.text
    # "Factures" is both an imported folder and a default label: one label
    assert r.json() == {"labels_created": 4, "mails_imported": 2, "filed": 1, "proposed": 1}
    labels = {l["name"]: l for l in client.get("/labels").json()}
    assert set(labels) == {"Famille", "Factures", "Newsletters", "Mes comptes"}
    assert labels["Factures"]["default_key"] == "invoices" and labels["Factures"]["validated_mails"] == 1
    # the imported folder is an example: the reply in the inbox gets its label by the thread
    assert journal(client, "Re: Noël") == [("auto_filed", "thread", "Famille", None)]
    assert journal(client, "Noël") == [] and client.get("/decisions").json()["total"] == 2   # no line for the import
    assert [f["label_id"] for f in client.get("/folders").json() if f["folder"] == "Famille"] == [labels["Famille"]["id"]]
    again = client.post("/onboarding", json={"folders": [
        {"account_id": account_id, "folder": "Famille", "type": "contact", "name": "Famille"}], "defaults": [{"key": "bank"}]})
    assert again.json() == {"labels_created": 0, "mails_imported": 0, "filed": 0, "proposed": 0}


def test_onboarding_is_all_or_nothing(client, box):
    box.add_mail("Famille", make_mail(subject="Noël"))
    account_id = connect(client)
    r = client.post("/onboarding", json={
        "folders": [{"account_id": account_id, "folder": "Famille", "type": "contact", "name": "Famille"},
                    {"account_id": account_id, "folder": "Absent", "type": "topic", "name": "X"}]})
    assert r.status_code == 404 and "Absent" in r.json()["detail"]
    assert client.get("/labels").json() == []
    r = client.post("/onboarding", json={"folders": [{"account_id": account_id, "folder": "INBOX", "type": "topic", "name": "X"}]})
    assert r.status_code == 400
    assert client.post("/onboarding", json={"defaults": [{"key": "loisirs"}]}).status_code == 400


# ---------------------------------------------------------------- the end of milestone 3, from the app

def test_labels_without_ai_and_the_journal_from_the_api(client, box):
    """A mail of a known contact, a mail of a known service and a newsletter get their label
    without AI, and GET /decisions?mail_id= shows each decision with its source."""
    box.add_mail("INBOX", make_mail(subject="Dimanche", sender="alice@famille.example", when=days_ago(4)), days_ago(4))
    box.add_mail("INBOX", make_mail(subject="Votre relevé", sender="info@mail.banque.fr", headers=[AUTH_OK],
                                    when=days_ago(3)), days_ago(3))
    box.add_mail("INBOX", make_mail(subject="Alerte sécurité", sender="alerte@banque.fr", when=days_ago(2), headers=[
        ("Authentication-Results", f"{SERVER}; dkim=pass header.d=escroc.example; dmarc=fail")]), days_ago(2))
    box.add_mail("INBOX", make_mail(subject="La lettre", sender="lettre@go.example", headers=[UNSUBSCRIBE],
                                    when=days_ago(1)), days_ago(1))
    account_id = connect(client)
    client.post("/onboarding", json={"defaults": [{"key": "bank"}, {"key": "newsletters"}]})
    family = client.post("/labels", json={"type": "contact", "name": "Famille"}).json()["id"]
    client.post("/contact-rules", json={"label_id": family, "kind": "address", "value": "alice@famille.example"})

    # the mailbox's server is not confirmed yet: the table of services stays silent, and says so
    assert journal(client, "Votre relevé") == [("withheld", "domain_table", "Banque", None)]
    assert client.get("/decisions", params={"mail_id": mail_id(client, "Votre relevé")}).json()["decisions"][0][
        "reason"] == "auth_server_not_confirmed"
    client.put(f"/accounts/{account_id}/auth-server", json={"server": SERVER})

    assert journal(client, "Dimanche") == [("auto_filed", "rule", "Famille", None)]
    assert journal(client, "Votre relevé")[-1] == ("proposed", "domain_table", "Banque", None)
    assert journal(client, "La lettre") == [("proposed", "list_unsubscribe", "Newsletters", None)]
    spoofed = client.get("/decisions", params={"mail_id": mail_id(client, "Alerte sécurité")}).json()["decisions"]
    assert [(d["action"], d["source"], d["reason"]) for d in spoofed] == [
        ("withheld", "domain_table", "sender_not_authenticated")]

    # "to sort": the reason of each suggestion, and no score for these sources
    assert to_sort(client) == {"La lettre": [("Newsletters", "list_unsubscribe", None, None)],
                               "Alerte sécurité": [],
                               "Votre relevé": [("Banque", "domain_table", "banque.fr", None)]}
    listed = {m["subject"]: [(x["label"], x["status"]) for x in m["labels"]] for m in client.get("/mails").json()["mails"]}
    assert listed["Dimanche"] == [("Famille", "validated")] and listed["Votre relevé"] == [("Banque", "proposed")]
    assert [m["subject"] for m in client.get("/mails", params={"label_id": family}).json()["mails"]] == ["Dimanche"]


# ---------------------------------------------------------------- the user's decisions

@pytest.fixture
def sorted_box(client, box):
    """Three mails waiting: a known service, a newsletter, and one with no suggestion."""
    box.add_mail("INBOX", make_mail(subject="Votre relevé", sender="info@banque.fr", headers=[AUTH_OK]))
    box.add_mail("INBOX", make_mail(subject="La lettre", sender="lettre@go.example", headers=[UNSUBSCRIBE]))
    box.add_mail("INBOX", make_mail(subject="Réunion", sender="contact@asso.example"))
    account_id = connect(client)
    client.post("/onboarding", json={"defaults": [{"key": "bank"}, {"key": "newsletters"}]})
    client.put(f"/accounts/{account_id}/auth-server", json={"server": SERVER})
    return {l["name"]: l["id"] for l in client.get("/labels").json()}


def decide(client, subject, **data):
    r = client.post(f"/mails/{mail_id(client, subject)}/decision", json=data)
    assert r.status_code == 200, r.text
    return r.json()


def test_accepting_a_suggestion(client, sorted_box):
    r = decide(client, "Votre relevé", action="label", label_id=sorted_box["Banque"])
    assert [(x["label"], x["status"]) for x in r["labels"]] == [("Banque", "validated")] and r["rule_offer"] is None
    assert journal(client, "Votre relevé")[-1] == ("accepted", "domain_table", "Banque", "Banque")
    assert "Votre relevé" not in to_sort(client)
    assert next(l for l in client.get("/labels").json() if l["name"] == "Banque")["validated_mails"] == 1


def test_choosing_another_label_is_a_correction(client, sorted_box):
    r = decide(client, "La lettre", action="label", label_id=sorted_box["Banque"])
    assert [(x["label"], x["status"], x["source"]) for x in r["labels"]] == [("Banque", "validated", "user")]
    assert journal(client, "La lettre") == [("proposed", "list_unsubscribe", "Newsletters", None),
                                            ("corrected", "list_unsubscribe", "Newsletters", "Banque")]
    # the rejected suggestion is not proposed again
    client.post("/sync")
    assert "La lettre" not in to_sort(client)


def test_filing_a_mail_that_had_no_suggestion_offers_a_rule(client, sorted_box):
    asso = client.post("/labels", json={"type": "contact", "name": "Asso"}).json()["id"]
    r = decide(client, "Réunion", action="label", label_id=asso)
    assert r["rule_offer"] == {"label_id": asso, "kind": "address", "value": "contact@asso.example"}
    assert journal(client, "Réunion") == [("filed", "user", None, "Asso")]
    client.post("/contact-rules", json=r["rule_offer"])
    again = decide(client, "Réunion", action="label", label_id=asso)
    assert again["rule_offer"] == {"label_id": asso, "kind": "domain", "value": "asso.example"}


def test_a_contact_label_does_not_remove_the_topic_suggestion(client, sorted_box):
    contact = client.post("/labels", json={"type": "contact", "name": "Ma banque"}).json()["id"]
    r = decide(client, "Votre relevé", action="label", label_id=contact)
    assert sorted((x["label"], x["status"]) for x in r["labels"]) == [("Banque", "proposed"), ("Ma banque", "validated")]
    assert "Votre relevé" in to_sort(client)                      # its topic is still to decide


def test_removing_a_label(client, sorted_box):
    decide(client, "Votre relevé", action="label", label_id=sorted_box["Banque"])
    r = decide(client, "Votre relevé", action="remove", label_id=sorted_box["Banque"])
    assert r["labels"] == []
    assert journal(client, "Votre relevé")[-1] == ("rejected", "domain_table", "Banque", None)
    again = client.post(f"/mails/{mail_id(client, 'Votre relevé')}/decision",
                        json={"action": "remove", "label_id": sorted_box["Banque"]})
    assert again.status_code == 404


def test_ignoring_a_mail(client, sorted_box):
    decide(client, "La lettre", action="ignore")
    decide(client, "Réunion", action="ignore")
    assert set(to_sort(client)) == {"Votre relevé"}
    assert [j[:2] for j in journal(client, "La lettre")][-2:] == [("ignored", "user"), ("ignored", "list_unsubscribe")]
    assert [j[:2] for j in journal(client, "Réunion")] == [("ignored", "user"), ("ignored", "user")]
    client.post("/sync")
    assert set(to_sort(client)) == {"Votre relevé"}               # an ignored mail does not come back


def test_decisions_that_are_refused(client, sorted_box):
    relevé = mail_id(client, "Votre relevé")
    assert client.post("/mails/9999/decision", json={"action": "ignore"}).status_code == 404
    assert client.post(f"/mails/{relevé}/decision", json={"action": "label"}).status_code == 400
    assert client.post(f"/mails/{relevé}/decision", json={"action": "label", "label_id": 9999}).status_code == 404
    assert client.post(f"/mails/{relevé}/decision", json={"action": "déplacer"}).status_code == 422


def test_a_validated_label_is_an_example_for_the_thread(client, sorted_box, box):
    """What the user validates teaches the engine: the reply to a mail filed by hand gets
    its label at the next sync."""
    box.add_mail("INBOX", make_mail(subject="Question", sender="x@inconnu.example", message_id="<q@x>"))
    client.post("/sync")
    decide(client, "Question", action="label", label_id=sorted_box["Banque"])
    box.add_mail("INBOX", make_mail(subject="Re: Question", sender="y@inconnu.example", in_reply_to="<q@x>"))
    client.post("/sync")
    assert journal(client, "Re: Question") == [("auto_filed", "thread", "Banque", None)]


def test_removing_a_mailbox_removes_the_labels_of_its_mails(client, sorted_box):
    decide(client, "Votre relevé", action="label", label_id=sorted_box["Banque"])
    account_id = client.get("/accounts").json()[0]["id"]
    assert client.delete(f"/accounts/{account_id}").status_code == 204
    assert all(l["validated_mails"] == 0 and l["proposed_mails"] == 0 for l in client.get("/labels").json())
    assert client.get("/decisions").json()["total"] > 0           # the journal is append-only
