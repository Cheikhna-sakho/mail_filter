"""`decisions` table: the journal of what was predicted and what the user decided.

Append-only: a row is never updated nor deleted. It keeps the prediction as it was at the
time (label, confidence, version of the method), because `mail_labels` only holds the
current state. The reliability figures of the app are computed from this table.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel

from app.labels.model import now


class Decision(SQLModel, table=True):
    __tablename__ = "decisions"

    id: Optional[int] = Field(default=None, primary_key=True)
    at: datetime = Field(default_factory=now, index=True)
    mail_id: int = Field(foreign_key="mails.id", index=True)
    label_type: str                                       # contact / topic
    # --- what the engine had predicted
    predicted_label_id: Optional[int] = Field(default=None, foreign_key="labels.id", index=True)
    # [{"label_id": int, "confidence": float, "source": str}], best first: what the "to sort" screen showed
    suggestions: list = Field(default_factory=list, sa_column=Column(JSON))
    source: Optional[str] = None                          # labels/type.py `Source`; None: no suggestion
    confidence: Optional[float] = None
    method_version: str = ""
    label_mode: Optional[str] = None                      # mode of the predicted label at that time
    threshold: Optional[float] = None                     # automatic filing threshold at that time
    # --- what happened
    # What the engine did: proposed (shown in "to sort") · auto_filed (validated by the engine) ·
    # withheld (a source had a label for this mail and did not propose it: see `reason`).
    # What the user did: accepted (kept the prediction) · corrected (chose another label) ·
    # rejected (wrong, no other label) · ignored. See sorting/type.py `Action`.
    action: str
    reason: Optional[str] = None                          # why a suggestion was withheld (sorting/type.py)
    chosen_label_id: Optional[int] = Field(default=None, foreign_key="labels.id")
    sampled_for_review: bool = False                      # automatic filing drawn for the "to check" sample
