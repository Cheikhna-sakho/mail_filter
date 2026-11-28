"""Inputs and outputs of the /accounts routes."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class NewImapAccount(BaseModel):
    server: str = Field(min_length=1)
    port: int = 993
    address: str = Field(min_length=3)
    password: str = Field(min_length=1)
    name: Optional[str] = None


class AccountOut(BaseModel):
    id: int
    type: str
    address: str
    name: str
    server: Optional[str]
    status: str
    error: Optional[str]
    last_sync: Optional[datetime]
    mail_count: int
    auth_server: Optional[str]              # confirmed by the user, None otherwise
    auth_server_detected: Optional[str]     # the name found most often in the mails, to confirm
    auth_server_detected_mails: int         # mails whose header carries that name…
    auth_server_mails: int                  # …out of the mails that have such a header


class AuthServerChoice(BaseModel):
    """The server the user trusts for this mailbox; None to take the confirmation back."""
    server: Optional[str] = None
