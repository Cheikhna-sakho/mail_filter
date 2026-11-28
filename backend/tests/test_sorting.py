"""The three steps of the sorting engine, on an in-memory database. No network, no model:
vectors are written by hand."""

from datetime import datetime, timedelta, timezone

import mailsort
import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from app import config
from app.database.database import create_db_engine, session
from app.embeddings.model import Embedding
from app.embeddings.store import ensure_embeddings, from_blob, to_blob
from app.labels.model import ContactRule, Label, MailLabel
from app.mails.model import Mail
from app.sorting import history as history_module
from app.sorting.history import history_suggestion
from app.sorting.model import Decision
from app.sorting.rules import rule_suggestion
from app.sorting.thread import parent_ids, thread_suggestions

MODEL = "test-model"
START = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def db(tmp_path):
    with session(create_db_engine(tmp_path / "app.db")) as s:
        yield Db(s)


class Db:
    """Short builders: a label, a mail with its vector, a label put on a mail."""

    def __init__(self, s):
        self.s, self.day = s, 0

    def label(self, name, type="topic"):
        label = Label(type=type, name=name)
        self.s.add(label)
        self.s.commit()
        return label

    def mail(self, vector=None, sender="alice@exemple.fr", day=None, **fields):
        self.day = self.day + 1 if day is None else day
        fields.setdefault("date", START + timedelta(days=self.day))
        mail = Mail(account_id=1, provider_id=f"INBOX:1:{self.day}:{len(fields)}:{id(fields)}",
                    sender_address=sender, **fields)
        self.s.add(mail)
        self.s.commit()
        if vector is not None:
            self.s.add(Embedding(mail_id=mail.id, model=fields.get("model", MODEL), vector=to_blob(vector),
                                 text_hash=""))
            self.s.commit()
        return mail

    def put(self, mail, label, validated_by="user", status="validated", source="user"):
        self.s.add(MailLabel(mail_id=mail.id, label_id=label.id, source=source, status=status,
                             validated_by=validated_by if status == "validated" else None))
        self.s.commit()

    def filed(self, label, vector, validated_by="user", **fields):
        mail = self.mail(vector, **fields)
        self.put(mail, label, validated_by, source="history" if validated_by == "auto" else "user")
        return mail


A, B, C = [1, 0, 0], [0, 1, 0], [0, 0, 1]


# ---------------------------------------------------------------- tables

def test_one_label_per_type_and_name(db):
    db.label("Banque")
    db.label("Banque", type="contact")      # same name, other type: allowed
    with pytest.raises(IntegrityError):
        db.label("Banque")


def test_a_label_is_put_once_on_a_mail(db):
    label, mail = db.label("Banque"), db.mail()
    db.put(mail, label)
    with pytest.raises(IntegrityError):
        db.put(mail, label)


def test_the_journal_keeps_the_prediction_as_it_was(db):
    label, mail = db.label("Banque"), db.mail()
    db.s.add(Decision(mail_id=mail.id, label_type="topic", predicted_label_id=label.id,
                      suggestions=[{"label_id": label.id, "confidence": 0.8}], source="history",
                      confidence=0.8, method_version="history-1|m|k5|floor0.00", label_mode="suggestion",
                      threshold=0.9, action="accepted", chosen_label_id=label.id))
    db.s.commit()
    row = db.s.exec(select(Decision)).one()
    assert row.suggestions == [{"label_id": label.id, "confidence": 0.8}]
    assert row.at is not None and row.sampled_for_review is False


# ---------------------------------------------------------------- vectors

def test_vector_round_trip():
    assert from_blob(to_blob([0.5, -1.0, 2.0])).tolist() == [0.5, -1.0, 2.0]


class FakeProvider:
    model, local = MODEL, True

    def __init__(self):
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        return [[float(len(t)), 1.0] for t in texts]


def test_vectors_are_computed_once_and_redone_when_the_text_changes(db):
    mails = [db.mail(subject=f"Sujet {n}") for n in range(3)]
    provider = FakeProvider()
    assert ensure_embeddings(db.s, provider, mails, batch_size=2) == 3
    db.s.commit()
    assert [len(c) for c in provider.calls] == [2, 1]             # batches
    assert "Sujet 0" in provider.calls[0][0] and "alice@exemple.fr" in provider.calls[0][0]
    assert ensure_embeddings(db.s, provider, mails, batch_size=2) == 0
    mails[0].subject = "Autre sujet"
    assert ensure_embeddings(db.s, provider, mails, batch_size=2) == 1
    db.s.commit()
    assert len(db.s.exec(select(Embedding)).all()) == 3


# ---------------------------------------------------------------- step 1: thread

def test_parents_closest_first():
    mail = Mail(account_id=1, provider_id="x", message_id="<d>", in_reply_to="<c>", references="<a> <b> <c>")
    assert parent_ids(mail) == ["<c>", "<b>", "<a>"]


def test_a_reply_gets_the_labels_of_the_mail_it_answers(db):
    bank, alice = db.label("Banque"), db.label("Alice", type="contact")
    parent = db.mail(message_id="<p>")
    db.put(parent, bank)
    db.put(parent, alice)
    by_type = {s.label_type: s for s in thread_suggestions(db.s, db.mail(message_id="<r>", in_reply_to="<p>"))}
    assert by_type["topic"].best.label_id == bank.id and by_type["contact"].best.label_id == alice.id
    assert by_type["topic"].source == "thread" and by_type["topic"].best.confidence == 1.0
    assert by_type["topic"].method_version == config.THREAD_VERSION


def test_the_closest_labelled_parent_wins(db):
    old, recent = db.label("Ancien"), db.label("Récent")
    db.put(db.mail(message_id="<a>"), old)
    db.put(db.mail(message_id="<b>"), recent)
    db.mail(message_id="<c>")                                 # direct parent, not labelled
    reply = db.mail(message_id="<d>", in_reply_to="<c>", references="<a> <b> <c>")
    assert thread_suggestions(db.s, reply)[0].best.label_id == recent.id


def test_thread_ignores_proposed_rejected_and_automatic_labels(db):
    label = db.label("Banque")
    for n, (status, validated_by) in enumerate([("proposed", None), ("rejected", None), ("validated", "auto")]):
        parent = db.mail(message_id=f"<p{n}>")
        db.put(parent, label, validated_by, status)
        assert thread_suggestions(db.s, db.mail(message_id=f"<r{n}>", in_reply_to=f"<p{n}>")) == []


def test_no_thread_no_suggestion(db):
    assert thread_suggestions(db.s, db.mail(message_id="<seul>")) == []


# ---------------------------------------------------------------- step 2: rules

def rule(db, label, kind, value):
    db.s.add(ContactRule(label_id=label.id, kind=kind, value=value))
    db.s.commit()


def test_known_address(db):
    alice = db.label("Alice", type="contact")
    rule(db, alice, "address", "alice@exemple.fr")
    s = rule_suggestion(db.s, db.mail(sender="Alice@Exemple.fr"))
    assert (s.label_type, s.source, s.best.label_id, s.best.confidence) == ("contact", "rule", alice.id, 1.0)
    assert s.method_version == "rules-1|address"


def test_address_before_domain(db):
    alice, company = db.label("Alice", type="contact"), db.label("Société", type="contact")
    rule(db, company, "domain", "exemple.fr")
    rule(db, alice, "address", "alice@exemple.fr")
    assert rule_suggestion(db.s, db.mail(sender="alice@exemple.fr")).best.label_id == alice.id
    assert rule_suggestion(db.s, db.mail(sender="bob@exemple.fr")).best.label_id == company.id


def test_no_domain_rule_for_a_webmail(db):
    someone = db.label("Quelqu'un", type="contact")
    rule(db, someone, "domain", "gmail.com")                  # even if such a rule exists
    assert rule_suggestion(db.s, db.mail(sender="inconnu@gmail.com")) is None


def test_a_rule_never_decides_a_topic(db):
    rule(db, db.label("Factures", type="topic"), "address", "alice@exemple.fr")
    assert rule_suggestion(db.s, db.mail(sender="alice@exemple.fr")) is None


def test_unknown_sender_no_rule(db):
    assert rule_suggestion(db.s, db.mail(sender="inconnu@ailleurs.fr")) is None
    assert rule_suggestion(db.s, db.mail(sender="")) is None


# ---------------------------------------------------------------- step 3: history

def test_five_close_neighbors_under_one_label(db):
    bank = db.label("Banque")
    for _ in range(5):
        db.filed(bank, A)
    s = history_suggestion(db.s, db.mail(A), "topic", MODEL)
    assert s.source == "history" and s.best.label_id == bank.id
    assert s.best.confidence == pytest.approx(1.0)
    assert s.method_version == f"history-1|{MODEL}|k5|floor0.00"


def test_a_single_neighbor_cannot_look_certain(db):
    db.filed(db.label("Banque"), A)
    assert history_suggestion(db.s, db.mail(A), "topic", MODEL).best.confidence == pytest.approx(0.2)


def test_up_to_three_labels_heaviest_first(db):
    labels = [db.label(n) for n in ("Un", "Deux", "Trois", "Quatre")]
    for label, vector in zip(labels, ([1, 0.1, 0, 0], [1, 0.3, 0, 0], [1, 0.6, 0, 0], [1, 1, 0, 0])):
        db.filed(label, vector)
    db.filed(labels[1], [1, 0.3, 0, 0])
    s = history_suggestion(db.s, db.mail([1, 0, 0, 0]), "topic", MODEL)
    assert [c.label_id for c in s.candidates] == [labels[1].id, labels[0].id, labels[2].id]
    assert s.candidates[0].confidence > s.candidates[1].confidence > s.candidates[2].confidence


def test_automatic_validations_do_not_vote(db):
    """DECISIONS.md, 6: a label the engine validated on its own is not an example. Here five
    automatic filings under "Faux" surround the new mail, and one user validation under
    "Vrai" is further away: only the user's one votes."""
    wrong, right = db.label("Faux"), db.label("Vrai")
    for _ in range(5):
        db.filed(wrong, A, validated_by="auto")
    db.filed(right, [0.6, 0.8, 0])
    s = history_suggestion(db.s, db.mail(A), "topic", MODEL)
    assert [c.label_id for c in s.candidates] == [right.id]
    assert s.best.confidence < 0.2                            # one distant voter out of five seats


def test_only_automatic_validations_no_suggestion(db):
    label = db.label("Banque")
    for _ in range(5):
        db.filed(label, A, validated_by="auto")
    assert history_suggestion(db.s, db.mail(A), "topic", MODEL) is None


@pytest.mark.parametrize("validated_by", ["user", "rule", "thread", "import"])
def test_user_rule_thread_and_import_validations_vote(db, validated_by):
    label = db.label("Banque")
    db.filed(label, A, validated_by=validated_by)
    assert history_suggestion(db.s, db.mail(A), "topic", MODEL).best.label_id == label.id


def test_imported_folders_are_examples(db):
    """The folders imported on the welcome screen are the user's own filings: they vote in
    the history and are copied along a thread, like a label validated by hand."""
    label = db.label("Banque")
    parent = db.mail(A, message_id="<releve@banque.fr>")
    db.s.add(MailLabel(mail_id=parent.id, label_id=label.id, source="import", status="validated",
                       validated_by="import"))
    db.s.commit()
    reply = db.mail(A, in_reply_to="<releve@banque.fr>")
    assert history_suggestion(db.s, reply, "topic", MODEL).best.label_id == label.id
    assert [c.label_id for c in thread_suggestions(db.s, reply)[0].candidates] == [label.id]


def test_proposed_and_rejected_labels_do_not_vote(db):
    label = db.label("Banque")
    for status in ("proposed", "rejected"):
        db.put(db.mail(A), label, status=status)
    assert history_suggestion(db.s, db.mail(A), "topic", MODEL) is None


def test_only_older_mails_vote(db):
    label = db.label("Banque")
    new = db.mail(A, day=10)
    db.filed(label, A, day=11)                                # filed after the mail arrived
    db.filed(label, A, day=10)                                # same instant: not strictly older
    assert history_suggestion(db.s, new, "topic", MODEL) is None
    db.filed(label, A, day=9)
    assert history_suggestion(db.s, new, "topic", MODEL).best.label_id == label.id


def test_each_label_type_has_its_own_vote(db):
    bank, alice = db.label("Banque"), db.label("Alice", type="contact")
    example = db.filed(bank, A)
    db.put(example, alice)
    new = db.mail(A)
    assert history_suggestion(db.s, new, "topic", MODEL).best.label_id == bank.id
    assert history_suggestion(db.s, new, "contact", MODEL).best.label_id == alice.id


def test_vectors_of_another_model_are_not_compared(db):
    db.filed(db.label("Banque"), A)
    new = db.mail(A)
    db.s.add(Embedding(mail_id=new.id, model="other-model", vector=to_blob(A), text_hash=""))
    db.s.commit()
    assert history_suggestion(db.s, new, "topic", "other-model") is None


def test_no_vector_or_no_date_no_suggestion(db):
    db.filed(db.label("Banque"), A)
    assert history_suggestion(db.s, db.mail(), "topic", MODEL) is None
    assert history_suggestion(db.s, db.mail(A, date=None), "topic", MODEL) is None


def test_similarity_floor(db, monkeypatch):
    db.filed(db.label("Banque"), [0.6, 0.8, 0])               # similarity 0.6 with A
    new = db.mail(A)
    assert history_suggestion(db.s, new, "topic", MODEL) is not None
    monkeypatch.setattr(config, "HISTORY_MIN_SIMILARITY", 0.7)
    assert history_suggestion(db.s, new, "topic", MODEL) is None


def test_the_app_votes_with_the_function_the_evals_measure(db, monkeypatch):
    assert history_module.vote_shares is mailsort.vote_shares
    seen = []
    monkeypatch.setattr(history_module, "vote_shares", lambda n, k, floor: seen.append(list(n)) or [])
    db.filed(db.label("Banque"), A)
    history_suggestion(db.s, db.mail(A), "topic", MODEL)
    assert len(seen) == 1 and seen[0][0][0] == pytest.approx(1.0)
