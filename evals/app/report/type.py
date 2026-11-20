import argparse
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from app.config import Config
from app.dataset.type import Mail
from app.evaluation.metrics import accuracy, with_folder
from app.evaluation.thresholds import Choice
from app.methods.type import Prediction, RuleResult


@dataclass
class Split:
    """One split of the dataset. Lists are aligned: rules[i] and res[method][i] are the
    answers for mails[i]."""
    mails: List[Mail]
    rules: List[RuleResult]
    res: Dict[str, List[Prediction]]     # "jev_fr" / "jev_en" / "llm" / "history" → predictions

    @property
    def n(self) -> int:
        return len(self.mails)


@dataclass
class ReportContext:
    """Everything a section of the report can read."""
    args: argparse.Namespace
    cfg: Config
    folders: List[str]
    counts: Dict[str, Dict[str, int]]    # split → {"filed": n, "none": n} for the whole dataset
    validation: Split                    # where the thresholds are chosen
    test: Split                          # where they are verified
    choices: Dict[str, Choice] = field(default_factory=dict)   # method → threshold kept
    curve: Optional[list] = None         # learning curve of the history on the test split (--curve)
    # History on the test split when every neighbor votes (no similarity floor): suggesting
    # is not filing, so the floor chosen for filing is not needed there. None if it is the same.
    history_no_floor: Optional[List[Prediction]] = None
    anonymized: bool = False
    folder_types: Dict[str, str] = field(default_factory=dict)   # folder → "contact" / "topic"

    @property
    def names(self) -> Dict[str, str]:
        """Readable name of each method."""
        return {"jev_fr": "Jev, French criteria", "jev_en": "Jev, English criteria",
                "llm": f"LLM ({self.cfg.llm_model})", "history": "History (nearest neighbors)"}

    @property
    def best_jev(self) -> Optional[str]:
        """The Jev variant (French or English criteria) with the best accuracy on the
        VALIDATION split, if Jev was run: this too is a choice, so not made on the test split."""
        v = self.validation
        jevs = [k for k in ("jev_fr", "jev_en") if k in v.res]
        return max(jevs, key=lambda k: accuracy(v.res[k], v.mails, with_folder(v.mails)) or 0) if jevs else None

    @property
    def main_methods(self) -> List[str]:
        """The methods shown in the threshold and calibration sections."""
        return [k for k in ("history", self.best_jev, "llm") if k and k in self.test.res]
