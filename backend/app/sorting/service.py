"""The sorting pipeline: what happens to a mail after it is imported.

For each label type, the first source that answers decides (a cascade, in the order of
`spec.md`):

    contact:  thread -> contact rule
    topic:    thread -> known service (domain_table), then List-Unsubscribe

The thread and the user's contact rules validate the label. The other sources only
propose it (`PROPOSING_SOURCES`), unless the label is in `auto` mode. Every label written
here comes with a line of the `decisions` journal. No model, no network.

The history step (`history.py`) is not called yet: no embeddings provider is configured.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlmodel import Session, select

from app.accounts.model import Account
from app.labels.model import Label, MailLabel
from app.labels.type import LABEL_TYPES, PROPOSING_SOURCES
from app.mails.model import Mail
from app.mails.service import unique_mail_ids

from .domains import domain_suggestion
from .model import Decision
from .newsletter import newsletter_suggestion
from .rules import rule_suggestion
from .thread import thread_suggestions
from .type import Suggestion, Withheld

logger = logging.getLogger("mailfilter.sorting")

COMMIT_EVERY = 200      # mails sorted between two commits


def now() -> datetime:
    return datetime.now(timezone.utc)


def _withhold(s: Session, mail: Mail, withheld: Withheld) -> Optional[Decision]:
    """Notes once in the journal that a source held a suggestion back, and why."""
    already = s.exec(select(Decision.id).where(
        Decision.mail_id == mail.id, Decision.action == "withheld", Decision.source == withheld.source,
        Decision.predicted_label_id == withheld.label_id, Decision.reason == withheld.reason)).first()
    if already is not None:
        return None
    decision = Decision(mail_id=mail.id, label_type=withheld.label_type, predicted_label_id=withheld.label_id,
                        source=withheld.source, method_version=withheld.method_version, action="withheld",
                        reason=withheld.reason)
    s.add(decision)
    return decision


def _suggestions(s: Session, mail: Mail, account: Optional[Account], label_type: str,
                 thread: Dict[str, Suggestion], journal: List[Decision]) -> List[Suggestion]:
    """The suggestions for one label type, the deciding one first."""
    if label_type in thread:
        return [thread[label_type]]
    if label_type == "contact":
        rule = rule_suggestion(s, mail)
        return [rule] if rule else []
    found = []
    service = domain_suggestion(s, mail, account)
    if isinstance(service, Withheld):
        decision = _withhold(s, mail, service)
        if decision is not None:
            journal.append(decision)
    elif service is not None:
        found.append(service)
    newsletter = newsletter_suggestion(s, mail)
    if newsletter is not None:
        found.append(newsletter)
    return found


def sort_mail(s: Session, mail: Mail, account: Optional[Account]) -> List[Decision]:
    """Runs the cascade for one mail and writes its labels and the lines of the journal
    (added to the session, not committed). Returns the lines written.

    A label type that already has a proposed or validated label on this mail is left alone,
    and a label already put on the mail (even rejected) is never proposed again: running
    this twice changes nothing."""
    journal: List[Decision] = []
    existing = s.exec(select(MailLabel, Label.type).join(Label, Label.id == MailLabel.label_id)
                      .where(MailLabel.mail_id == mail.id)).all()
    settled = {label_type for row, label_type in existing if row.status in ("proposed", "validated")}
    seen = {row.label_id for row, _ in existing}
    thread = {suggestion.label_type: suggestion for suggestion in thread_suggestions(s, mail)}
    for label_type in LABEL_TYPES:
        if label_type in settled:
            continue
        entries = []                    # (suggestion, candidate, rank within its source), best first
        for suggestion in _suggestions(s, mail, account, label_type, thread, journal):
            rank = 0
            for candidate in suggestion.candidates:
                if candidate.label_id not in seen:
                    seen.add(candidate.label_id)
                    rank += 1
                    entries.append((suggestion, candidate, rank))
        if not entries:
            continue
        deciding, first, _ = entries[0]
        label = s.get(Label, first.label_id)
        if deciding.source in PROPOSING_SOURCES:
            # proposes; files on its own only for a label the user switched to automatic mode
            validated_by = "auto" if label.mode == "auto" else None
        else:
            validated_by = deciding.source                      # thread / rule: validates
        when = now()
        for suggestion, candidate, rank in entries:
            # the thread copies every label of the parent; elsewhere only the first one may be validated
            validated = validated_by is not None and suggestion is deciding and (
                candidate is first or deciding.source == "thread")
            s.add(MailLabel(mail_id=mail.id, label_id=candidate.label_id, source=suggestion.source,
                            confidence=candidate.confidence, rank=rank,
                            status="validated" if validated else "proposed",
                            validated_by=validated_by if validated else None,
                            method_version=suggestion.method_version,
                            decided_at=when if validated else None))
        decision = Decision(
            mail_id=mail.id, label_type=label_type, predicted_label_id=first.label_id,
            suggestions=[{"label_id": c.label_id, "confidence": c.confidence, "source": sg.source}
                         for sg, c, _ in entries],
            source=deciding.source, confidence=first.confidence, method_version=deciding.method_version,
            label_mode=label.mode, action="auto_filed" if validated_by else "proposed")
        s.add(decision)
        journal.append(decision)
    s.flush()                            # the next mail of the thread must see these labels
    return journal


def sort_mails(s: Session, account_id: Optional[int] = None, again: bool = False) -> dict:
    """Sorts the mails the engine has not looked at yet, oldest first (a reply comes after
    the mail it answers). `again=True` looks at every mail again: for when something the
    engine relies on changed (a new label, a new rule, a confirmed server); mails that
    already have their labels are left as they are.

    Only one row per Message-ID is sorted (`unique_mail_ids`). Commits. Returns counters."""
    query = select(Mail).where(Mail.id.in_(unique_mail_ids()))
    if not again:
        query = query.where(Mail.sorted_at.is_(None))
    if account_id is not None:
        query = query.where(Mail.account_id == account_id)
    mails = s.exec(query.order_by(Mail.date.asc().nulls_first(), Mail.id)).all()
    accounts = {account.id: account for account in s.exec(select(Account)).all()}
    counters = {"mails": len(mails), "proposed": 0, "auto_filed": 0, "withheld": 0}
    for n, mail in enumerate(mails, 1):
        for decision in sort_mail(s, mail, accounts.get(mail.account_id)):
            counters[decision.action] += 1
        mail.sorted_at = now()
        s.add(mail)
        if n % COMMIT_EVERY == 0:
            s.commit()
    s.commit()
    if mails:
        logger.info("Sorted %(mails)d mails: %(auto_filed)d filed, %(proposed)d proposed, "
                    "%(withheld)d withheld", counters)
    return counters
