"""What every step of the sorting engine returns: the same shape, whatever the source."""

from dataclasses import dataclass
from typing import Final, List, Literal, Optional

# `decisions.action`. The engine writes the first two when it sorts a mail, the user's
# answer is a second row with one of the others: reliability figures only count those.
Action = Literal["proposed", "auto_filed", "withheld", "accepted", "corrected", "rejected", "ignored"]
ENGINE_ACTIONS: Final = ("proposed", "auto_filed", "withheld")
USER_ACTIONS: Final = ("accepted", "corrected", "rejected", "ignored")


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
