"""Default labels, the table of known services, and the migration that adds their columns."""

import sqlite3

import mailsort
import pytest
from sqlalchemy import inspect

from app import config
from app.database.database import create_db_engine, migrate, session
from app.labels import defaults
from app.labels.defaults import DEFAULT_LABELS, read_service_domains, service_label_key
from app.labels.model import Label
from app.labels.type import PROPOSING_SOURCES, VOTING_VALIDATIONS
from app.mails.model import Mail

TABLE = {"banque.fr": "bank", "colis.exemple.com": "orders_deliveries"}


# ---------------------------------------------------------------- default labels

def test_the_nine_default_labels():
    assert list(DEFAULT_LABELS.values()) == [
        "Factures", "Banque", "Impôts et administratif", "Santé", "Commandes et livraisons",
        "Voyages", "Abonnements", "Newsletters", "Réseaux sociaux"]
    assert defaults.NEWSLETTERS_KEY in DEFAULT_LABELS


def test_a_renamed_default_label_keeps_its_key(tmp_path):
    with session(create_db_engine(tmp_path / "app.db")) as s:
        label = Label(type="topic", name="Mes comptes", default_key="bank")
        s.add(label)
        s.commit()
        assert s.get(Label, label.id).default_key == "bank"


def test_proposing_sources_never_validate_by_themselves():
    """DECISIONS.md, 8: the table of services and List-Unsubscribe are not validations, so
    their labels are not examples until the user validates them."""
    assert {"domain_table", "list_unsubscribe"} <= set(PROPOSING_SOURCES)
    assert not set(PROPOSING_SOURCES) & set(VOTING_VALIDATIONS)
    assert "import" in VOTING_VALIDATIONS and "auto" not in VOTING_VALIDATIONS


# ---------------------------------------------------------------- table of known services

def test_the_committed_file_is_valid():
    table = read_service_domains()
    assert table and set(table.values()) <= set(DEFAULT_LABELS)
    assert not set(table) & mailsort.WEBMAILS
    assert all(d == d.lower() and "." in d and "@" not in d for d in table)
    # by design: an invoice can come from anyone, a newsletter is a List-Unsubscribe header
    assert not {"invoices", "newsletters"} & set(table.values())


def test_the_table_is_not_used_before_its_review(monkeypatch):
    defaults.service_domains.cache_clear()
    monkeypatch.setattr(config, "DOMAIN_TABLE_REVIEWED", False)
    assert defaults.service_domains() == {}
    assert service_label_key("impots.gouv.fr") is None
    defaults.service_domains.cache_clear()
    monkeypatch.setattr(config, "DOMAIN_TABLE_REVIEWED", True)
    assert defaults.service_domains() == read_service_domains()
    defaults.service_domains.cache_clear()


def test_a_subdomain_finds_its_parent():
    assert service_label_key("banque.fr", TABLE) == "bank"
    assert service_label_key("Mail.Infos.Banque.FR", TABLE) == "bank"
    assert service_label_key("colis.exemple.com", TABLE) == "orders_deliveries"
    assert service_label_key("exemple.com", TABLE) is None           # the parent of a listed domain
    assert service_label_key("mabanque.fr", TABLE) is None           # not a subdomain
    assert service_label_key("fr", {"fr": "bank"}) is None           # never a bare top-level domain


def test_a_webmail_is_never_a_service():
    assert service_label_key("gmail.com", {"gmail.com": "bank"}) is None


@pytest.mark.parametrize("line, error", [
    ("exemple.fr,loisirs,Exemple", "unknown label key"),
    ("orange.fr,subscriptions,Orange", "webmail"),
    ("banque.fr,bank,Encore", "listed twice"),
])
def test_a_mistake_in_the_file_is_refused(tmp_path, line, error):
    path = tmp_path / "domains.csv"
    path.write_text(f"# comment\ndomain,label_key,service\nbanque.fr,bank,Banque\n{line}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        read_service_domains(path)


# ---------------------------------------------------------------- migration

def old_database(path):
    """A database as milestone 1 created it: no signal columns on `mails`, no key on `labels`."""
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE mails (id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL, provider_id VARCHAR NOT NULL,
            message_id VARCHAR, in_reply_to VARCHAR, "references" VARCHAR, date DATETIME,
            sender_name VARCHAR NOT NULL, sender_address VARCHAR NOT NULL, recipients VARCHAR NOT NULL,
            subject VARCHAR NOT NULL, excerpt VARCHAR NOT NULL, source_folder VARCHAR NOT NULL);
        CREATE TABLE labels (id INTEGER PRIMARY KEY, type VARCHAR NOT NULL, name VARCHAR NOT NULL,
            mode VARCHAR NOT NULL, created_at DATETIME NOT NULL);
        INSERT INTO mails VALUES (1, 1, 'INBOX:1:1', '<a@x>', NULL, NULL, NULL, 'Alice', 'alice@exemple.fr',
            '', 'Bonjour', 'Texte', 'INBOX');
        INSERT INTO labels VALUES (1, 'topic', 'Banque', 'suggestion', '2026-01-01 00:00:00');
    """)
    db.commit()
    db.close()


def test_an_old_database_gets_the_new_columns_and_keeps_its_rows(tmp_path):
    path = tmp_path / "app.db"
    old_database(path)
    engine = create_db_engine(path)
    columns = {c["name"] for c in inspect(engine).get_columns("mails")}
    assert {"list_unsubscribe", "sender_auth", "auth_server"} <= columns
    with session(engine) as s:
        mail = s.get(Mail, 1)
        assert (mail.subject, mail.excerpt) == ("Bonjour", "Texte")
        assert mail.list_unsubscribe is None and mail.sender_auth is None     # not read yet
        assert s.get(Label, 1).default_key is None
    assert migrate(engine) == []                                              # nothing left to add


# ---------------------------------------------------------------- review of the table

def test_sender_domains_of_the_imported_mails(tmp_path):
    """What the user reads the table against: the domains really seen, how many of their
    mails were authenticated, and the line of the table that covers them."""
    from app.labels.review import sender_domain_rows
    table = read_service_domains()
    listed = next(iter(table))
    engine = create_db_engine(tmp_path / "app.db")
    with session(engine) as s:
        senders = [(f"info@mail.{listed}", "dmarc", True), (f"info@mail.{listed}", "fail", False),
                   (f"autre@{listed}", None, None), ("ami@gmail.com", "dkim", False),
                   ("x@inconnu.example", "none", False)]
        for n, (address, auth, unsubscribe) in enumerate(senders):
            s.add(Mail(account_id=1, provider_id=f"INBOX:1:{n}", sender_address=address,
                       sender_auth=auth, list_unsubscribe=unsubscribe))
        s.commit()
    rows = {r["domain"]: r for r in sender_domain_rows(tmp_path / "app.db")}
    sub = rows[f"mail.{listed}"]
    assert (sub["mails"], sub["auth_known"], sub["auth_ok"], sub["auth_ok_share"]) == (2, 2, 1, "0.50")
    assert (sub["table_domain"], sub["table_label"], sub["list_unsubscribe"]) == (listed, table[listed], 1)
    assert rows[listed]["auth_ok_share"] == "" and rows[listed]["auth_known"] == 0       # not read yet
    assert rows["gmail.com"]["webmail"] == "yes" and rows["gmail.com"]["table_domain"] == ""
    assert rows["inconnu.example"]["table_domain"] == ""
