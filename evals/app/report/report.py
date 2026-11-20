"""report.md: the summary of an evaluation, section after section."""

from typing import Callable, Final, List

from . import sections
from .type import ReportContext

SECTIONS: Final[List[Callable[[ReportContext], List[str]]]] = [
    sections.header,
    sections.overview,
    sections.suggestions_top_n,
    sections.thresholds,
    sections.calibration,
    sections.cascade_without_llm,
    sections.cascade_with_llm,
    sections.history_learning_curve,
    sections.per_folder,
    sections.confusions,
    sections.reading_guide,
]


def build_report(ctx: ReportContext) -> str:
    lines = []
    for section in SECTIONS:
        lines += section(ctx)
    return "\n".join(lines) + "\n"
