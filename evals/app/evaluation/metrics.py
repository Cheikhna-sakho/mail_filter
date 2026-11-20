"""The numbers of the report: rates with their confidence interval, selective filing, cost.

Vocabulary:
- a method **files** a mail when it names a folder with a confidence at or above the threshold;
  otherwise the mail stays "to sort";
- **precision among the filed mails**: the share of filed mails that are in the right folder.
  Filing a "no folder" mail anywhere is an error;
- **coverage**: the share of all the mails that are filed.
"""

import math
import statistics
from dataclasses import dataclass
from typing import Optional, Tuple

from app import config


def pct(x):
    return f"{100 * x:.1f}%"


def wilson(k: int, n: int, z: float = 1.96) -> Optional[Tuple[float, float]]:
    """95% confidence interval (Wilson score) of a rate observed as k successes out of n.
    Unlike the naive ± formula it stays inside [0, 1] and is not empty at 0% or 100%:
    10 out of 10 gives [72%, 100%], not "100% for sure"."""
    if n <= 0:
        return None
    p = k / n
    denominator = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denominator
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, centre - half), min(1.0, centre + half)


def rate(k: int, n: int) -> str:
    """"93.2% [89.1–95.9] (191/205)": the rate, its 95% Wilson interval, the counts."""
    if n <= 0:
        return "—"
    lo, hi = wilson(k, n)
    return f"{100 * k / n:.1f}% [{100 * lo:.1f}–{100 * hi:.1f}] ({k}/{n})"


def is_correct(prediction, mail) -> bool:
    """The predicted folder is the expected one. Never true for a "no folder" mail:
    the only right answer there is not to file it."""
    return mail["folder"] != config.NO_FOLDER and prediction["pred"] == mail["folder"]


def hits(res, mails, indices=None) -> Tuple[int, int]:
    """(correct, total) when every answer is taken, whatever its confidence."""
    idx = list(range(len(mails)) if indices is None else indices)
    return sum(1 for i in idx if is_correct(res[i], mails[i])), len(idx)


def suggestions(prediction) -> list:
    """The folders a method proposes for a mail, most likely first. A method with a single
    answer (the rules) proposes that one folder, or nothing."""
    top = prediction.get("top")
    if top is None:
        return [prediction["pred"]] if prediction.get("pred") else []
    return top


def top_hits(res, mails, n: int, indices=None) -> Tuple[int, int]:
    """(mails whose expected folder is among the first n suggestions, total). A "no folder"
    mail has no right suggestion: leave it out of `indices`."""
    idx = list(range(len(mails)) if indices is None else indices)
    return sum(1 for i in idx if mails[i]["folder"] != config.NO_FOLDER
               and mails[i]["folder"] in suggestions(res[i])[:n]), len(idx)


def accuracy(res, mails, indices=None) -> Optional[float]:
    k, n = hits(res, mails, indices)
    return k / n if n else None


def with_folder(mails):
    """Indices of the mails that do have an expected folder."""
    return [i for i, m in enumerate(mails) if m["folder"] != config.NO_FOLDER]


@dataclass
class Selective:
    """What happens when only the answers at or above a confidence threshold are filed."""
    n: int = 0             # mails looked at
    filed: int = 0         # filed automatically
    correct: int = 0       # filed in the right folder
    none: int = 0          # "no folder" mails among the mails looked at
    none_filed: int = 0    # "no folder" mails filed anyway (always an error)

    @property
    def precision(self) -> Optional[float]:
        return self.correct / self.filed if self.filed else None

    @property
    def coverage(self) -> float:
        return self.filed / self.n if self.n else 0.0


def confidence_of(prediction) -> float:
    """A rule has no confidence: it applies (1.0) or it does not."""
    return prediction.get("confidence", 1.0 if prediction["pred"] else 0.0)


def files(prediction, threshold: float) -> bool:
    return prediction["pred"] is not None and confidence_of(prediction) >= threshold


def selective(res, mails, threshold: float, indices=None) -> Selective:
    s = Selective()
    for i in (range(len(mails)) if indices is None else indices):
        s.n += 1
        no_folder = mails[i]["folder"] == config.NO_FOLDER
        s.none += no_folder
        if files(res[i], threshold):
            s.filed += 1
            s.correct += is_correct(res[i], mails[i])
            s.none_filed += no_folder
    return s


def median_ms(res) -> float:
    """Median time of the requests that succeeded (a failed one has no time)."""
    times = [r["ms"] for r in res if not r.get("error")]
    return statistics.median(times) if times else 0.0


def cost_per_1000(res, price_in, price_out=0.0):
    """Dollars for 1,000 mails, from the average tokens per mail and the price per million tokens."""
    if not res:
        return 0.0
    tin = statistics.mean(r["tokens_in"] for r in res)
    tout = statistics.mean(r["tokens_out"] for r in res)
    return 1000 * (tin * price_in + tout * price_out) / 1e6
