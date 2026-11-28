"""`mails` table: a mail imported from a mailbox.

Labels live in `labels/`, vectors in `embeddings/`.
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
    # True while its folder is being imported again (the server renumbered it) and this mail
    # has not been found again yet: see sync/service.py.
    reimport_pending: bool = False
    # When the sorting engine last looked at this mail; None: not yet (sorting/service.py).
    sorted_at: Optional[datetime] = None
    # --- Header signals (shared/mailtext `signals`). None: imported before these columns
    # existed and not read again yet (sync/service.py reads these headers alone, read-only).
    list_unsubscribe: Optional[bool] = None              # the mail has a List-Unsubscribe header
    sender_auth: Optional[str] = None                    # dmarc / dkim / fail / none (mailtext.AUTH_*)
    auth_server: Optional[str] = None                    # authserv-id of the header that says so
