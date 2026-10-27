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
