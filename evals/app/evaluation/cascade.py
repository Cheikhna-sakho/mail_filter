"""The cascade of the app: sender rules first, then the history, otherwise "to sort".

A rule has no confidence, so nothing holds it back when it is wrong. This module compares
ways of using the rules; the settings of each one are chosen on the validation split.

    always    a rule files as soon as it applies
    agree     a rule files only if the history proposes the same folder
    contact   a rule files only into a folder declared as a contact folder (folders.csv, `type`)
    never     no rule: the history alone
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from app import config

from .metrics import files, is_correct

VARIANTS = ("always", "agree", "contact", "never")


@dataclass
class Outcome:
    n: int = 0
    filed: int = 0
    correct: int = 0
    none: int = 0                 # "no folder" mails looked at
    none_filed: int = 0           # … filed anyway
    by_stage: Counter = field(default_factory=Counter)        # stage → mails filed
    correct_by_stage: Counter = field(default_factory=Counter)

    @property
    def precision(self) -> Optional[float]:
        return self.correct / self.filed if self.filed else None


@dataclass
class Settings:
    history: Optional[float]      # confidence threshold of the history stage (None: it never files)
    agree: float = 0.0            # `agree` only: minimum confidence of the history when it confirms a rule


def rule_files(variant: str, rule, history, types: Dict[str, str], settings: Settings) -> bool:
    if not rule["pred"] or variant == "never":
        return False
    if variant == "agree":
        return history is not None and history["pred"] == rule["pred"] and history["confidence"] >= settings.agree
    if variant == "contact":
        return types.get(rule["pred"]) == "contact"
    return True


def run_cascade(split, variant: str, settings: Settings, types: Dict[str, str], tail=()) -> Outcome:
    """`tail`: [(name, predictions, threshold)], stages tried after the history (Jev…)."""
    out = Outcome()
    history = split.res.get("history")
    for i, m in enumerate(split.mails):
        out.n += 1
        no_folder = m["folder"] == config.NO_FOLDER
        out.none += no_folder
        h = history[i] if history else None
        if rule_files(variant, split.rules[i], h, types, settings):
            stage, answer = "rules", split.rules[i]
        elif h is not None and settings.history is not None and files(h, settings.history):
            stage, answer = "history", h
        else:
            stage = next((name for name, predictions, threshold in tail
                          if threshold is not None and files(predictions[i], threshold)), None)
            if stage is None:
                continue
            answer = next(predictions for name, predictions, _ in tail if name == stage)[i]
        out.filed += 1
        out.by_stage[stage] += 1
        if is_correct(answer, m):
            out.correct += 1
            out.correct_by_stage[stage] += 1
        out.none_filed += no_folder
    return out


def candidate_settings(variant: str, has_history: bool) -> List[Settings]:
    thresholds: List[Optional[float]] = (list(config.THRESHOLDS) if has_history else []) + [None]
    if variant != "agree":
        return [Settings(t) for t in thresholds]
    # Below the history threshold, the agreement threshold decides; above it the history files anyway
    return [Settings(t, a) for t in thresholds for a in [0.0] + list(config.THRESHOLDS) if t is None or a <= t]


def choose_cascade(validation, variant: str, target: float, types, tail=(),
                   min_filed: int = config.MIN_FILED) -> Tuple[Optional[Settings], Optional[Outcome]]:
    """The settings filing the most validation mails while reaching the target precision
    (the strictest ones if several file as many). (None, None) if none reaches it."""
    best = None
    for s in candidate_settings(variant, "history" in validation.res):
        o = run_cascade(validation, variant, s, types, tail)
        if o.filed < min_filed or o.precision < target:
            continue
        key = (o.filed, s.history if s.history is not None else 2.0, s.agree)
        if best is None or key > best[0]:
            best = (key, s, o)
    return (best[1], best[2]) if best else (None, None)
