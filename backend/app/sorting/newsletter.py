"""Newsletters: a mail with a List-Unsubscribe header gets the "Newsletters" default label
as a suggestion. It only ever proposes (DECISIONS.md, decision 8).

The header is written by the sender, and nothing here depends on who the sender is: a
spoofed mail gains nothing by carrying it.
"""

from typing import Optional

from sqlmodel import Session, select

from app import config
from app.labels.defaults import DEFAULT_LABEL_TYPE, NEWSLETTERS_KEY
from app.labels.model import Label
from app.mails.model import Mail

from .type import Candidate, Suggestion

SOURCE = "list_unsubscribe"


def newsletter_suggestion(s: Session, mail: Mail) -> Optional[Suggestion]:
    """None without the header, or when the user did not keep the "Newsletters" label.
    The header is there or not: no confidence scale."""
    if not mail.list_unsubscribe:
        return None
    label_id = s.exec(select(Label.id).where(Label.default_key == NEWSLETTERS_KEY,
                                             Label.type == DEFAULT_LABEL_TYPE)).first()
    if label_id is None:
        return None
    return Suggestion(DEFAULT_LABEL_TYPE, SOURCE, config.NEWSLETTER_VERSION, [Candidate(label_id, 1.0)])
