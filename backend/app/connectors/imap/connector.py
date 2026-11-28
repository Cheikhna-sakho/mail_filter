"""IMAP connector (imapclient), read-only by construction.

The IMAP client is never used directly: it goes through ReadOnlyClient (client.py),
which only exposes read commands.
"""

import logging
import socket
import ssl
from datetime import date, datetime
from typing import Callable, Iterator

from imapclient import IMAPClient

from app import config
from app.connectors.base import Connector
from app.connectors.type import Batch, ConnectorError, RawMail

from .client import SIGNAL_HEADERS_ITEM, ReadOnlyClient, create_imap_client

logger = logging.getLogger("mailfilter.imap")


def _internal_date(d):
    """imapclient returns INTERNALDATE as naive local time: make the timezone explicit."""
    if isinstance(d, datetime) and d.tzinfo is None:
        return d.astimezone()
    return d


def folder_excluded(name: str, flags, delimiter) -> bool:
    flags = {(f.decode() if isinstance(f, bytes) else str(f)).lower() for f in flags}
    if flags & config.EXCLUDED_FLAGS:
        return True
    sep = delimiter.decode() if isinstance(delimiter, bytes) else (delimiter or "/")
    last = name.split(sep)[-1].strip().lower() if sep else name.strip().lower()
    return name.strip().lower() in config.EXCLUDED_FOLDER_NAMES or last in config.EXCLUDED_FOLDER_NAMES


class ImapConnector(Connector):
    def __init__(self, server: str, port: int, address: str, password: str,
                 client_factory: Callable = create_imap_client):
        self.server, self.port, self.address = server, port, address
        self._password = password
        self._client_factory = client_factory

    # ------------------------------------------------------------ connection
    def _connect(self) -> ReadOnlyClient:
        try:
            client = ReadOnlyClient(self._client_factory(self.server, self.port))
        except (socket.gaierror, ConnectionRefusedError):
            raise ConnectorError(f"Serveur IMAP introuvable ou injoignable : {self.server}:{self.port}")
        except (socket.timeout, TimeoutError):
            raise ConnectorError(f"Le serveur {self.server} ne répond pas.")
        except (ssl.SSLError, OSError) as e:
            raise ConnectorError(f"Connexion impossible à {self.server}:{self.port} ({type(e).__name__}).")
        try:
            client.login(self.address, self._password)
        except IMAPClient.Error:
            self._close(client)
            raise ConnectorError("Connexion refusée : adresse ou mot de passe incorrect "
                                 "(Gmail : il faut un mot de passe d'application).")
        return client

    @staticmethod
    def _close(client):
        try:
            client.logout()
        except Exception:
            pass

    def check(self) -> None:
        client = self._connect()
        try:
            self._folders(client)
        finally:
            self._close(client)

    # ------------------------------------------------------------ reading
    def _folders(self, client) -> list:
        return [name for flags, delim, name in client.list_folders() if not folder_excluded(name, flags, delim)]

    def list_folders(self) -> list:
        client = self._connect()
        try:
            return self._folders(client)
        finally:
            self._close(client)

    def new_mails(self, cursor: dict, since: date) -> Iterator[Batch]:
        client = self._connect()
        try:
            for folder in self._folders(client):
                yield from self._new_mails_in_folder(client, folder, cursor.get(folder), since)
        except IMAPClient.Error as e:
            raise ConnectorError(f"Erreur du serveur IMAP pendant la lecture ({type(e).__name__}).")
        finally:
            self._close(client)

    def signal_headers(self, provider_ids: list) -> dict:
        by_folder = {}
        for provider_id in provider_ids:
            try:
                folder, uidvalidity, uid = provider_id.rsplit(":", 2)
                by_folder.setdefault(folder, []).append((int(uidvalidity), int(uid), provider_id))
            except ValueError:
                continue
        found = {}
        client = self._connect()
        try:
            importable = set(self._folders(client))
            for folder, mails in by_folder.items():
                if folder not in importable:
                    continue
                current = int(client.select_folder(folder).get(b"UIDVALIDITY", 0))
                uids = {uid: provider_id for uidvalidity, uid, provider_id in mails if uidvalidity == current}
                ordered = sorted(uids)
                for n in range(0, len(ordered), config.FETCH_BATCH_SIZE):
                    for uid, data in client.fetch(ordered[n:n + config.FETCH_BATCH_SIZE], [SIGNAL_HEADERS_ITEM]).items():
                        # Servers do not all spell the answer key the same way
                        header = next((v for k, v in data.items()
                                       if isinstance(k, bytes) and k.upper().startswith(b"BODY[HEADER.FIELDS")), None)
                        if uid in uids and header is not None:
                            found[uids[uid]] = header
        except IMAPClient.Error as e:
            raise ConnectorError(f"Erreur du serveur IMAP pendant la lecture ({type(e).__name__}).")
        finally:
            self._close(client)
        return found

    def _new_mails_in_folder(self, client, folder, cur, since) -> Iterator[Batch]:
        info = client.select_folder(folder)
        uidvalidity = int(info.get(b"UIDVALIDITY", 0))
        if cur and cur.get("uidvalidity") == uidvalidity:
            last = int(cur.get("last_uid", 0))
            # "n:*" always returns at least the last message, even if it is < n: filter again
            uids = sorted(u for u in client.search(["UID", f"{last + 1}:*"]) if u > last)
            reset = False
        else:
            # First import, or UIDVALIDITY changed: the old UIDs are worthless
            last = 0
            uids = sorted(client.search(["SINCE", since]))
            reset = bool(cur)
        if reset:
            logger.info("Folder reset (UIDVALIDITY changed), full re-import")
        if not uids and (reset or not cur):
            # Empty folder: save the cursor anyway
            yield Batch(folder, [], {"uidvalidity": uidvalidity, "last_uid": last}, reset)
            return
        for n in range(0, len(uids), config.FETCH_BATCH_SIZE):
            batch_uids = uids[n:n + config.FETCH_BATCH_SIZE]
            sizes = client.fetch(batch_uids, ["RFC822.SIZE", "INTERNALDATE"])
            small = [u for u in batch_uids if sizes.get(u, {}).get(b"RFC822.SIZE", 0) <= config.MAX_MESSAGE_SIZE]
            large = [u for u in batch_uids if u not in small]
            contents = {}
            if small:
                contents.update({u: d.get(b"BODY[]") for u, d in client.fetch(small, ["BODY.PEEK[]"]).items()})
            if large:
                contents.update({u: d.get(b"BODY[HEADER]") for u, d in client.fetch(large, ["BODY.PEEK[HEADER]"]).items()})
            mails = [RawMail(f"{folder}:{uidvalidity}:{u}", contents[u],
                             _internal_date(sizes.get(u, {}).get(b"INTERNALDATE")))
                     for u in batch_uids if contents.get(u)]
            yield Batch(folder, mails, {"uidvalidity": uidvalidity, "last_uid": batch_uids[-1]},
                        reset and n == 0)
