"""What every step of the sorting engine returns: the same shape, whatever the source."""

from dataclasses import dataclass
from typing import Final, List, Literal, Optional

# `decisions.action`. The engine writes the first two when it sorts a mail, the user's
# answer is a second row with one of the others: reliability figures only count those.
Action = Literal["proposed", "auto_filed", "accepted", "corrected", "rejected", "ignored"]
ENGINE_ACTIONS: Final = ("proposed", "auto_filed")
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
