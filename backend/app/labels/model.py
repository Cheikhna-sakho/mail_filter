"""`labels`, `contact_rules` and `mail_labels` tables.

A label is a contact (who writes) or a topic (what the mail is about). Putting a label on
a mail only writes a row here: nothing is ever changed on the mail server.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def now() -> datetime:
    return datetime.now(timezone.utc)


class Label(SQLModel, table=True):
    __tablename__ = "labels"
    __table_args__ = (UniqueConstraint("type", "name"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    type: str                                   # contact / topic
    name: str
    mode: str = "suggestion"                    # suggestion / auto
    # Key of the default label it was created from (labels/defaults.py), None otherwise.
    # The table of known services points to this key, so renaming the label keeps the link.
    default_key: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=now)


class ContactRule(SQLModel, table=True):
    """A sender address or domain that always means one contact label."""
    __tablename__ = "contact_rules"
    __table_args__ = (UniqueConstraint("kind", "value"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    label_id: int = Field(foreign_key="labels.id", index=True)
    kind: str                                   # address / domain
    value: str                                  # lowercase


class MailLabel(SQLModel, table=True):
    """A label proposed for a mail, or put on it."""
    __tablename__ = "mail_labels"
    __table_args__ = (UniqueConstraint("mail_id", "label_id"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    mail_id: int = Field(foreign_key="mails.id", index=True)
    label_id: int = Field(foreign_key="labels.id", index=True)
    source: str                                 # see labels/type.py `Source`
    confidence: float = 1.0
    rank: int = 1                               # 1 = first suggestion of its source for this mail
    status: str = "proposed"                    # proposed / validated / rejected
    validated_by: Optional[str] = None          # user / rule / thread / import / auto (see labels/type.py)
    method_version: str = ""                    # version of the method that proposed it
    created_at: datetime = Field(default_factory=now)
    decided_at: Optional[datetime] = None
