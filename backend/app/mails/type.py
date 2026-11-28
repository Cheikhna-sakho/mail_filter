"""Outputs of the /mails routes."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.labels.type import MailLabelOut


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
    labels: list[MailLabelOut] = []     # proposed and validated labels of the mail


class MailPage(BaseModel):
    mails: list[MailOut]
    total: int
    page: int
    page_size: int
