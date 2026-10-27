"""Outputs of the /mails routes."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class MailOut(BaseModel):
    id: int
    account_id: int
    account: str
    date: Optional[datetime]
    sender_name: str
    sender_address: str
    subject: str
    excerpt: str
    source_folder: str


class MailPage(BaseModel):
    mails: list[MailOut]
    total: int
    page: int
    page_size: int
