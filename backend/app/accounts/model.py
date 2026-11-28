"""`accounts` table: a connected mailbox."""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Account(SQLModel, table=True):
    __tablename__ = "accounts"

    id: Optional[int] = Field(default=None, primary_key=True)
    type: str = "imap"                                   # imap / gmail / outlook
    address: str
    name: str                                            # display name chosen by the user
    config: dict = Field(default_factory=dict, sa_column=Column(JSON))   # server, port… never a secret
    status: str = "new"                                  # new / ok / error
    error: Optional[str] = None                          # last error message, in French (shown in the UI)
    last_sync: Optional[datetime] = None
    # Name (authserv-id) of the server whose Authentication-Results headers are trusted for
    # this mailbox. None until the user confirmed it in the settings: the table of known
    # services does not apply to the mailbox before (DECISIONS.md, decision 9).
    auth_server: Optional[str] = None
    # IMAP: {"<folder>": {"uidvalidity": int, "last_uid": int}}
    cursor: dict = Field(default_factory=dict, sa_column=Column(JSON))
