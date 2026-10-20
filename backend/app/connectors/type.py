"""Types shared by every mailbox connector."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


class ConnectorError(Exception):
    """Connection or read error, with a message in French that can be shown as is."""


@dataclass
class RawMail:
    provider_id: str
    content: bytes                       # RFC 822 message (or only its header if too large)
    internal_date: Optional[datetime] = None


@dataclass
class Batch:
    """A batch of new mails from one folder, and the cursor to save after it."""
    folder: str
    mails: list = field(default_factory=list)          # list[RawMail]
    folder_cursor: dict = field(default_factory=dict)
    reset: bool = False                  # true: first delete the mails already imported from this folder
