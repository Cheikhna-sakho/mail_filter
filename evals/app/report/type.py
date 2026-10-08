import argparse
from dataclasses import dataclass
from typing import Dict, List, Optional

from app.config import Config
from app.dataset.type import Mail
from app.evaluation.metrics import accuracy
from app.methods.type import Prediction, RuleResult


@dataclass
class ReportContext:
    """Everything a section of the report can read. Lists are aligned on the tested mails:
    rules[i] and res[method][i] are the answers for mails[i]."""
    args: argparse.Namespace
    cfg: Config
    mails: List[Mail]                    # the tested mails only
    folders: List[str]
    rules: List[RuleResult]
    res: Dict[str, List[Prediction]]     # "jev_fr" / "jev_en" / "llm" / "history" → predictions
    curve: Optional[list] = None         # learning curve of the history (--curve)

    @property
    def n(self) -> int:
        return len(self.mails)

    @property
    def names(self) -> Dict[str, str]:
        """Readable name of each method."""
        return {"jev_fr": "Jev, French criteria", "jev_en": "Jev, English criteria",
                "llm": f"LLM ({self.cfg.llm_model})", "history": "History (nearest neighbors)"}

    @property
    def best_jev(self) -> Optional[str]:
        """The Jev variant (French or English criteria) with the best accuracy, if Jev was run."""
        jevs = [k for k in ("jev_fr", "jev_en") if k in self.res]
        return max(jevs, key=lambda k: accuracy(self.res[k], self.mails)) if jevs else None
