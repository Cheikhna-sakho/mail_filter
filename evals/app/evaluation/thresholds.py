"""Choosing a confidence threshold on the validation split.

The threshold is a setting of the method, like any other: if it were read on the mails used
to announce the result, the result would be flattering. So it is chosen here, on the
validation split, and the report then applies it once to the test split.
"""

from dataclasses import dataclass
from typing import List, Optional

from app import config

from .metrics import Selective, selective


@dataclass
class Choice:
    """The threshold kept for a method (None: no threshold reaches the target, the method
    never files on its own), and what it gives on the validation split."""
    threshold: Optional[float]
    validation: Optional[Selective]
    min_similarity: Optional[float] = None   # history only
    grid: Optional[List] = None              # [(threshold, Selective)] on the validation split


def choose_threshold(res, mails, target: float, grid=config.THRESHOLDS, min_filed: int = config.MIN_FILED) -> Choice:
    """The lowest threshold (so the one filing the most mails) whose precision among the
    filed validation mails reaches the target, provided it files at least `min_filed` mails."""
    rows = [(t, selective(res, mails, t)) for t in grid]
    for t, s in rows:
        if s.filed >= min_filed and s.precision >= target:
            return Choice(t, s, grid=rows)
    return Choice(None, None, grid=rows)


def choose_history(predictions_by_floor, mails, target: float) -> Choice:
    """History has two settings, the similarity floor and the threshold: the pair filing the
    most validation mails while reaching the target (the lowest floor if several are equal)."""
    best = None
    for floor in sorted(predictions_by_floor):
        choice = choose_threshold(predictions_by_floor[floor], mails, target)
        choice.min_similarity = floor
        if choice.threshold is not None and (best is None or best.threshold is None
                                             or choice.validation.filed > best.validation.filed):
            best = choice
        elif best is None:
            best = choice
    return best
