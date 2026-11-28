"""Common interface of the mailbox connectors (IMAP today, Gmail and Outlook next).

A connector only READS: no method moves, deletes, flags or labels a mail.
"""

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterator

from .type import Batch


class Connector(ABC):
    @abstractmethod
    def check(self) -> None:
        """Checks the connection; raises ConnectorError otherwise."""

    @abstractmethod
    def list_folders(self) -> list:
        """Importable folders (excluding Sent, Trash, Spam, Drafts)."""

    @abstractmethod
    def new_mails(self, cursor: dict, since: date) -> Iterator[Batch]:
        """Mails that arrived since the cursor; without a cursor, those received since `since`."""

    @abstractmethod
    def signal_headers(self, provider_ids: list) -> dict:
        """{provider_id: raw signal headers (mailtext.SIGNAL_HEADERS)} for mails already
        imported. A mail that is no longer on the server is left out."""
