"""What every step of the sorting engine returns: the same shape, whatever the source."""

from dataclasses import dataclass
from datetime import datetime
from typing import Final, List, Literal, Optional

from pydantic import BaseModel

from app.labels.type import MailLabelOut, RuleOffer

# `decisions.action`. The engine writes the first two when it sorts a mail, the user's
# answer is a second row with one of the others: reliability figures only count those.
#   accepted   the user kept the label the engine predicted
#   corrected  the engine predicted a label, the user chose another one
#   filed      the user put a label where the engine had predicted nothing
#   rejected   the user removed a label, without choosing another
#   ignored    the user left the mail without a label
Action = Literal["proposed", "auto_filed", "withheld", "accepted", "corrected", "filed", "rejected", "ignored"]
ENGINE_ACTIONS: Final = ("proposed", "auto_filed", "withheld")
USER_ACTIONS: Final = ("accepted", "corrected", "filed", "rejected", "ignored")


@dataclass(frozen=True)
class Candidate:
    label_id: int
    confidence: float       # between 0 and 1


@dataclass(frozen=True)
class Suggestion:
    """The labels one source proposes for one mail and one label type, best first
    (at most mailsort.TOP_N)."""
    label_type: str          # contact / topic
    source: str              # labels/type.py `Source`
    method_version: str      # which code and settings produced it: stored with every decision
    candidates: List[Candidate]

    @property
    def best(self) -> Optional[Candidate]:
        return self.candidates[0] if self.candidates else None


# Why the table of known services had a label for a mail and did not propose it
# (`decisions.reason`, DECISIONS.md decision 9).
REASON_NOT_AUTHENTICATED: Final = "sender_not_authenticated"      # no dmarc / dkim pass for the sender's domain
REASON_SERVER_NOT_CONFIRMED: Final = "auth_server_not_confirmed"  # the user has not confirmed the mailbox's server
REASON_OTHER_SERVER: Final = "auth_server_mismatch"               # the header was not written by that server


@dataclass(frozen=True)
class Withheld:
    """A source recognised the mail and proposes nothing, on purpose. Goes to the journal."""
    label_type: str
    source: str
    method_version: str
    label_id: int            # the label it would have proposed
    reason: str              # REASON_*


# ---------------------------------------------------------------- inputs / outputs of the routes

class ToSortMail(BaseModel):
    id: int
    account: str
    date: Optional[datetime]
    sender_name: str
    sender_address: str
    subject: str
    excerpt: str
    suggestions: List[MailLabelOut]     # proposed labels, the deciding one first
    labels: List[MailLabelOut]          # labels already validated (the other label type)


class ToSortPage(BaseModel):
    mails: List[ToSortMail]
    total: int
    page: int
    page_size: int


class UserDecision(BaseModel):
    """What the user does with a mail: put a label on it (one that was proposed or any
    other), remove a label, or leave the mail without a label."""
    action: Literal["label", "remove", "ignore"]
    label_id: Optional[int] = None      # required for label and remove


class UserDecisionResult(BaseModel):
    mail_id: int
    labels: List[MailLabelOut]          # the labels of the mail after the decision
    rule_offer: Optional[RuleOffer] = None


class DecisionOut(BaseModel):
    id: int
    at: datetime
    mail_id: int
    label_type: str
    action: str
    source: Optional[str]
    reason: Optional[str]
    predicted_label_id: Optional[int]
    predicted_label: Optional[str]
    chosen_label_id: Optional[int]
    chosen_label: Optional[str]
    confidence: Optional[float]
    method_version: str
    label_mode: Optional[str]
    suggestions: list


class DecisionPage(BaseModel):
    decisions: List[DecisionOut]
    total: int
    page: int
    page_size: int
