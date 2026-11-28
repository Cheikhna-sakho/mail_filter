"""The sorting pipeline without AI: thread, contact rule, known service, List-Unsubscribe.
What gets a label, who validates it, and what the journal says. No network, no model."""

import logging
from datetime import datetime, timedelta, timezone

import pytest
from sqlmodel import select

from app.accounts.model import Account
from app.database.database import create_db_engine, session
from app.keychain import keychain
from app.labels import defaults
from app.labels.model import ContactRule, Label, MailLabel
from app.mails.model import Mail
from app.sorting.examples import example_labels
from app.sorting.model import Decision
from app.sorting.service import sort_mail, sort_mails
from app.sync.service import SyncService

from .conftest import FakeImapServer, make_mail

START = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
SERVER = "mx.exemple.fr"
TABLE = {"banque.fr": "bank", "boutique.fr": "orders_deliveries", "sante.fr": "health"}


@pytest.fixture(autouse=True)
def reviewed_table(monkeypatch):
    """A small table of services, as if the user had reviewed the file."""
    monkeypatch.setattr(defaults, "service_domains", lambda: TABLE)


@pytest.fixture
def box(tmp_path):
    with session(create_db_engine(tmp_path / "app.db")) as s:
        yield Box(s)


class Box:
    """A mailbox with a confirmed server, the default labels "Banque", "Commandes" and
    "Newsletters", and short builders."""

    def __init__(self, s):
        self.s, self.n = s, 0
        self.account = Account(type="imap", address="moi@exemple.fr", name="Perso", auth_server=SERVER)
        s.add(self.account)
        s.commit()
        self.bank = self.label("Banque", default_key="bank")
        self.orders = self.label("Commandes et livraisons", default_key="orders_deliveries")
        self.news = self.label("Newsletters", default_key="newsletters")

    def label(self, name, type="topic", **fields):
        label = Label(type=type, name=name, **fields)
        self.s.add(label)
        self.s.commit()
        return label

    def mail(self, sender="alice@exemple.fr", auth="dmarc", server=SERVER, unsubscribe=False, **fields):
        self.n += 1
        mail = Mail(account_id=self.account.id, provider_id=f"INBOX:1:{self.n}", sender_address=sender,
                    sender_auth=auth, auth_server=server, list_unsubscribe=unsubscribe,
                    date=START + timedelta(days=self.n), **fields)
        self.s.add(mail)
        self.s.commit()
        return mail

    def sort(self, mail):
        journal = sort_mail(self.s, mail, self.account)
        self.s.commit()
        return journal

    def labels(self, mail):
        """(label name, source, status, validated_by) of the mail, in the order they were written."""
        rows = self.s.exec(select(MailLabel, Label.name).join(Label, Label.id == MailLabel.label_id)
                           .where(MailLabel.mail_id == mail.id).order_by(MailLabel.id)).all()
        return [(name, row.source, row.status, row.validated_by) for row, name in rows]

    def journal(self, mail=None):
        """(action, source, reason, predicted label id) of the journal, oldest first."""
        query = select(Decision).order_by(Decision.id)
        if mail is not None:
            query = query.where(Decision.mail_id == mail.id)
        return [(d.action, d.source, d.reason, d.predicted_label_id) for d in self.s.exec(query).all()]

    def examples(self):
        return [row.mail_id for row, _ in self.s.exec(example_labels()).all()]


# ---------------------------------------------------------------- contact rule

def test_a_known_contact_is_filed_and_the_journal_says_by_which_rule(box):
    family = box.label("Famille", type="contact")
    box.s.add(ContactRule(label_id=family.id, kind="address", value="alice@exemple.fr"))
    box.s.commit()
    mail = box.mail(auth="none")                     # the user's own rule: no authentication asked
    box.sort(mail)
    assert box.labels(mail) == [("Famille", "rule", "validated", "rule")]
    assert box.journal(mail) == [("auto_filed", "rule", None, family.id)]
    assert box.examples() == [mail.id]               # a rule the user wrote is an example


# ---------------------------------------------------------------- known service

def test_a_known_service_is_proposed_not_filed(box):
    mail = box.mail(sender="info@mail.banque.fr")
    box.sort(mail)
    assert box.labels(mail) == [("Banque", "domain_table", "proposed", None)]
    assert box.journal(mail) == [("proposed", "domain_table", None, box.bank.id)]
    assert box.examples() == []                      # DECISIONS.md 8: does not vote


def test_the_journal_keeps_the_version_of_the_table(box):
    from app import config
    mail = box.mail(sender="info@banque.fr")
    decision = box.sort(mail)[0]
    assert decision.method_version == config.DOMAINS_VERSION and decision.label_mode == "suggestion"
    assert decision.suggestions == [{"label_id": box.bank.id, "confidence": 1.0, "source": "domain_table"}]


def test_a_spoofed_sender_gets_no_suggestion_and_the_journal_says_why(box):
    """Phishing in the name of the bank: the From says banque.fr, the server says the mail
    was signed by someone else. No "Banque" on it."""
    mail = box.mail(sender="securite@banque.fr", auth="fail")
    box.sort(mail)
    assert box.labels(mail) == []
    assert box.journal(mail) == [("withheld", "domain_table", "sender_not_authenticated", box.bank.id)]


def test_no_authentication_header_no_suggestion(box):
    mail = box.mail(sender="info@banque.fr", auth="none", server="")
    box.sort(mail)
    assert box.labels(mail) == [] and box.journal(mail)[0][2] == "sender_not_authenticated"


def test_the_table_waits_for_a_confirmed_server(box):
    box.account.auth_server = None
    mail = box.mail(sender="info@banque.fr")
    box.sort(mail)
    assert box.labels(mail) == []
    assert box.journal(mail) == [("withheld", "domain_table", "auth_server_not_confirmed", box.bank.id)]


def test_a_header_from_another_server_is_not_trusted(box):
    """dmarc=pass, but written by a server that is not the mailbox's: it may be the sender's."""
    mail = box.mail(sender="info@banque.fr", server="mx.escroc.example")
    box.sort(mail)
    assert box.labels(mail) == []
    assert box.journal(mail) == [("withheld", "domain_table", "auth_server_mismatch", box.bank.id)]


def test_a_service_whose_label_was_not_kept_proposes_nothing(box):
    mail = box.mail(sender="info@sante.fr")          # "Santé" was not ticked on the welcome screen
    box.sort(mail)
    assert box.labels(mail) == [] and box.journal(mail) == []


def test_an_unknown_domain_and_a_webmail_propose_nothing(box, monkeypatch):
    monkeypatch.setattr(defaults, "service_domains", lambda: {**TABLE, "gmail.com": "bank"})
    for sender in ("x@inconnu.example", "ami@gmail.com"):
        mail = box.mail(sender=sender)
        box.sort(mail)
        assert box.labels(mail) == [] and box.journal(mail) == []


def test_the_draft_table_is_not_used(box, monkeypatch):
    """Until the user reviewed service_domains.csv, the source is silent."""
    from app import config
    monkeypatch.undo()
    defaults.service_domains.cache_clear()
    assert config.DOMAIN_TABLE_REVIEWED is False
    listed = next(iter(defaults.read_service_domains()))
    mail = box.mail(sender=f"info@{listed}")
    box.sort(mail)
    assert box.labels(mail) == [] and box.journal(mail) == []


# ---------------------------------------------------------------- newsletter

def test_a_newsletter_is_proposed(box):
    mail = box.mail(sender="lettre@go.example", auth="none", unsubscribe=True)
    box.sort(mail)
    assert box.labels(mail) == [("Newsletters", "list_unsubscribe", "proposed", None)]
    assert box.journal(mail) == [("proposed", "list_unsubscribe", None, box.news.id)]
    assert box.examples() == []


def test_a_service_that_also_unsubscribes_proposes_both_service_first(box):
    mail = box.mail(sender="promo@boutique.fr", unsubscribe=True)
    decision = box.sort(mail)[0]
    assert box.labels(mail) == [("Commandes et livraisons", "domain_table", "proposed", None),
                                ("Newsletters", "list_unsubscribe", "proposed", None)]
    assert (decision.source, decision.predicted_label_id) == ("domain_table", box.orders.id)
    assert [e["source"] for e in decision.suggestions] == ["domain_table", "list_unsubscribe"]


def test_a_spoofed_newsletter_keeps_the_newsletter_suggestion_only(box):
    mail = box.mail(sender="promo@boutique.fr", auth="fail", unsubscribe=True)
    box.sort(mail)
    assert box.labels(mail) == [("Newsletters", "list_unsubscribe", "proposed", None)]
    assert [(a, src) for a, src, _, _ in box.journal(mail)] == [("withheld", "domain_table"),
                                                                ("proposed", "list_unsubscribe")]


# ---------------------------------------------------------------- automatic mode

def test_a_label_in_auto_mode_is_filed_but_is_not_an_example(box):
    box.news.mode = "auto"
    box.s.add(box.news)
    box.s.commit()
    mail = box.mail(unsubscribe=True)
    decision = box.sort(mail)[0]
    assert box.labels(mail) == [("Newsletters", "list_unsubscribe", "validated", "auto")]
    assert (decision.action, decision.label_mode) == ("auto_filed", "auto")
    assert box.examples() == []                      # DECISIONS.md 6


def test_auto_mode_only_files_the_first_suggestion(box):
    box.news.mode = "auto"
    box.s.add(box.news)
    box.s.commit()
    mail = box.mail(sender="promo@boutique.fr", unsubscribe=True)     # "Commandes" decides, in suggestion mode
    box.sort(mail)
    assert [status for _, _, status, _ in box.labels(mail)] == ["proposed", "proposed"]


# ---------------------------------------------------------------- thread

def test_the_thread_comes_before_the_table_and_validates(box):
    travel = box.label("Voyages")
    parent = box.mail(message_id="<billets@x>")
    box.s.add(MailLabel(mail_id=parent.id, label_id=travel.id, source="user", status="validated", validated_by="user"))
    box.s.commit()
    reply = box.mail(sender="info@banque.fr", in_reply_to="<billets@x>", unsubscribe=True)
    box.sort(reply)
    assert box.labels(reply) == [("Voyages", "thread", "validated", "thread")]
    assert box.journal(reply) == [("auto_filed", "thread", None, travel.id)]


def test_a_proposal_is_not_copied_along_a_thread(box):
    parent = box.mail(sender="info@banque.fr", message_id="<releve@x>")
    box.sort(parent)                                 # "Banque" proposed, not validated
    reply = box.mail(in_reply_to="<releve@x>")
    box.sort(reply)
    assert box.labels(reply) == []


def test_contact_and_topic_are_decided_separately(box):
    bank_contact = box.label("Ma conseillère", type="contact")
    box.s.add(ContactRule(label_id=bank_contact.id, kind="address", value="conseil@banque.fr"))
    box.s.commit()
    mail = box.mail(sender="conseil@banque.fr")
    box.sort(mail)
    assert box.labels(mail) == [("Ma conseillère", "rule", "validated", "rule"),
                                ("Banque", "domain_table", "proposed", None)]
    assert [(a, src) for a, src, _, _ in box.journal(mail)] == [("auto_filed", "rule"), ("proposed", "domain_table")]


# ---------------------------------------------------------------- running it again

def test_sorting_twice_changes_nothing(box):
    mails = [box.mail(sender="info@banque.fr"), box.mail(sender="x@banque.fr", auth="fail"),
             box.mail(unsubscribe=True), box.mail()]
    first = sort_mails(box.s)
    assert first == {"mails": 4, "proposed": 2, "auto_filed": 0, "withheld": 1}
    before = (box.journal(), [box.labels(m) for m in mails])
    assert sort_mails(box.s)["mails"] == 0                            # nothing left to look at
    assert sort_mails(box.s, again=True) == {"mails": 4, "proposed": 0, "auto_filed": 0, "withheld": 0}
    assert (box.journal(), [box.labels(m) for m in mails]) == before


def test_sorting_again_after_something_changed(box):
    """A mail that got nothing is looked at again once the user confirms the server."""
    box.account.auth_server = None
    mail = box.mail(sender="info@banque.fr")
    sort_mails(box.s)
    box.account.auth_server = SERVER
    box.s.add(box.account)
    box.s.commit()
    assert sort_mails(box.s, again=True)["proposed"] == 1
    assert box.labels(mail) == [("Banque", "domain_table", "proposed", None)]
    assert [a for a, _, _, _ in box.journal(mail)] == ["withheld", "proposed"]      # append-only: both stay


def test_a_rejected_label_is_not_proposed_again(box):
    mail = box.mail(unsubscribe=True)
    sort_mails(box.s)
    row = box.s.exec(select(MailLabel).where(MailLabel.mail_id == mail.id)).one()
    row.status = "rejected"
    box.s.add(row)
    box.s.commit()
    sort_mails(box.s, again=True)
    assert box.labels(mail) == [("Newsletters", "list_unsubscribe", "rejected", None)]
    assert len(box.journal(mail)) == 1


def test_a_reply_imported_in_the_same_batch_sees_its_parent(box):
    travel = box.label("Voyages", type="contact")
    box.s.add(ContactRule(label_id=travel.id, kind="address", value="agence@voyages.example"))
    box.s.commit()
    parent = box.mail(sender="agence@voyages.example", message_id="<devis@x>")
    reply = box.mail(sender="autre@inconnu.example", in_reply_to="<devis@x>")
    sort_mails(box.s)
    assert box.labels(parent) == [("Voyages", "rule", "validated", "rule")]
    assert box.labels(reply) == [("Voyages", "thread", "validated", "thread")]


def test_only_one_copy_of_a_mail_is_sorted(box):
    first = box.mail(unsubscribe=True, message_id="<lettre@x>")
    copy = box.mail(unsubscribe=True, message_id="<lettre@x>")
    assert sort_mails(box.s)["mails"] == 1
    assert len(box.labels(first)) == 1 and box.labels(copy) == []


# ---------------------------------------------------------------- after a sync

AUTH_OK = ("Authentication-Results", f"{SERVER}; dmarc=pass")


def test_a_sync_sorts_the_new_mails(tmp_path, servers, client_factory, caplog):
    """The end of milestone 3, without the routes: a mail of a known contact, a mail of a
    known service and a newsletter get their label without AI, and the journal has the
    three lines with their source."""
    server = FakeImapServer()
    server.add_folder("INBOX")
    servers["imap.exemple.fr"] = server
    engine = create_db_engine(tmp_path / "app.db")
    with session(engine) as s:
        account = Account(type="imap", address="moi@exemple.fr", name="Perso", auth_server=SERVER,
                          config={"server": "imap.exemple.fr", "port": 993})
        family = Label(type="contact", name="Famille")
        bank = Label(type="topic", name="Mes comptes", default_key="bank")      # renamed by the user
        news = Label(type="topic", name="Newsletters", default_key="newsletters")
        s.add_all([account, family, bank, news])
        s.commit()
        s.add(ContactRule(label_id=family.id, kind="address", value="alice@exemple.fr"))
        s.commit()
        keychain.save(account.id, "secret")
        account_id = account.id
    server.add_mail("INBOX", make_mail(subject="Dimanche-Secret", sender="Alice <alice@exemple.fr>"))
    server.add_mail("INBOX", make_mail(subject="Votre relevé", sender="info@banque.fr", headers=[AUTH_OK]))
    server.add_mail("INBOX", make_mail(subject="Alerte sécurité", sender="alerte@banque.fr", headers=[
        ("Authentication-Results", f"{SERVER}; dkim=pass header.d=escroc.example; dmarc=fail")]))
    server.add_mail("INBOX", make_mail(subject="La lettre", sender="lettre@go.example",
                                       headers=[("List-Unsubscribe", "<mailto:stop@go.example>")]))
    service = SyncService(engine, client_factory)
    with caplog.at_level(logging.DEBUG):
        assert service.sync_account(account_id) == 4

    with session(engine) as s:
        rows = s.exec(select(Mail.subject, Label.name, MailLabel.source, MailLabel.status)
                      .join(MailLabel, MailLabel.mail_id == Mail.id).join(Label, Label.id == MailLabel.label_id)
                      .order_by(Mail.id)).all()
        journal = s.exec(select(Mail.subject, Decision.action, Decision.source, Decision.reason)
                         .join(Decision, Decision.mail_id == Mail.id).order_by(Mail.id)).all()
    assert rows == [("Dimanche-Secret", "Famille", "rule", "validated"),
                    ("Votre relevé", "Mes comptes", "domain_table", "proposed"),
                    ("La lettre", "Newsletters", "list_unsubscribe", "proposed")]
    assert journal == [("Dimanche-Secret", "auto_filed", "rule", None),
                       ("Votre relevé", "proposed", "domain_table", None),
                       ("Alerte sécurité", "withheld", "domain_table", "sender_not_authenticated"),
                       ("La lettre", "proposed", "list_unsubscribe", None)]
    assert "Sorted 4 mails" in caplog.text
    for forbidden in ("Dimanche-Secret", "alice@exemple.fr", "banque.fr"):           # rule 3: counters only
        assert forbidden not in caplog.text

    server.add_mail("INBOX", make_mail(subject="La lettre 2", sender="lettre@go.example",
                                       headers=[("List-Unsubscribe", "<mailto:stop@go.example>")]))
    service.sync_account(account_id)                                               # next cycle: only the new one
    with session(engine) as s:
        assert len(s.exec(select(Decision)).all()) == 5
        assert s.exec(select(Mail).where(Mail.sorted_at.is_(None))).all() == []
    assert server.modifications == []


def test_a_sorting_failure_does_not_fail_the_sync(tmp_path, servers, client_factory, monkeypatch):
    from app.sync import service as sync_module
    server = FakeImapServer()
    server.add_folder("INBOX")
    server.add_mail("INBOX", make_mail())
    servers["imap.exemple.fr"] = server
    engine = create_db_engine(tmp_path / "app.db")
    with session(engine) as s:
        account = Account(type="imap", address="moi@exemple.fr", name="Perso",
                          config={"server": "imap.exemple.fr", "port": 993})
        s.add(account)
        s.commit()
        keychain.save(account.id, "secret")
        account_id = account.id

    def broken(*args, **kwargs):
        raise RuntimeError("boom")
    monkeypatch.setattr(sync_module, "sort_mails", broken)
    assert SyncService(engine, client_factory).sync_account(account_id) == 1
    with session(engine) as s:
        assert s.get(Account, account_id).status == "ok"
