"""Read-only IMAP client: the only door to the server.

Folders are opened with EXAMINE (readonly=True) and messages are read with BODY.PEEK,
which does not set the \\Seen flag.
"""

from imapclient import IMAPClient

from app import config

# The header signals alone (shared/mailtext, SIGNAL_HEADERS), for mails that are already imported.
SIGNAL_HEADERS_ITEM = "BODY.PEEK[HEADER.FIELDS (FROM LIST-UNSUBSCRIBE AUTHENTICATION-RESULTS)]"

ALLOWED_FETCH_ITEMS = {"BODY.PEEK[]", "BODY.PEEK[HEADER]", SIGNAL_HEADERS_ITEM,
                       "RFC822.SIZE", "INTERNALDATE", "UID", "FLAGS"}


class ReadOnlyError(Exception):
    """Raised if code attempts an IMAP command that could modify the mailbox."""


class ReadOnlyClient:
    """IMAPClient wrapper that only allows reading.

    Any method missing from this class (move, delete_messages, add_flags, expunge, append…)
    raises ReadOnlyError instead of being forwarded to the server.
    """

    def __init__(self, client):
        self._client = client

    def login(self, user: str, password: str):
        return self._client.login(user, password)

    def list_folders(self):
        return self._client.list_folders()

    def select_folder(self, folder: str):
        return self._client.select_folder(folder, readonly=True)

    def search(self, criteria):
        return self._client.search(criteria)

    def fetch(self, uids, items):
        for item in items:
            if item.upper() not in ALLOWED_FETCH_ITEMS:
                raise ReadOnlyError(f"Lecture IMAP interdite (risque de modification) : {item}")
        return self._client.fetch(uids, items)

    def logout(self):
        return self._client.logout()

    def __getattr__(self, name):
        raise ReadOnlyError(f"Commande IMAP interdite (lecture seule) : {name}")


def create_imap_client(server: str, port: int):
    return IMAPClient(server, port=port, ssl=True, timeout=config.CONNECTION_TIMEOUT_S)
