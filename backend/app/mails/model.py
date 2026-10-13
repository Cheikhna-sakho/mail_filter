"""`mails` table: a mail imported from a mailbox.

The label and embedding tables come with milestones 3 and 4.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


class Mail(SQLModel, table=True):
    __tablename__ = "mails"
    __table_args__ = (UniqueConstraint("account_id", "provider_id"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    account_id: int = Field(foreign_key="accounts.id", index=True)
    provider_id: str                                     # IMAP: "<folder>:<uidvalidity>:<uid>"
    message_id: Optional[str] = Field(default=None, index=True)
    in_reply_to: Optional[str] = None
    references: Optional[str] = None
    date: Optional[datetime] = Field(default=None, index=True)   # UTC
    sender_name: str = ""
    sender_address: str = Field(default="", index=True)
    recipients: str = ""
    subject: str = ""
    excerpt: str = ""
    source_folder: str = ""
