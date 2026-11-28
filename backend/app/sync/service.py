"""Mailbox sync: initial then incremental import, periodic background task.

A mail keeps its row (its `id`) for as long as the app knows it: labels, decisions and
vectors point to that id. When a server renumbers a folder (UIDVALIDITY changed), the
folder is read again and each mail is matched with the row it already had; nothing the
user did is lost.

Logs only contain identifiers and counters, never mail content.
"""

import asyncio
import logging
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from sqlmodel import delete, select, update

from app import config
from app.accounts.model import Account
from app.connectors.base import Connector
from app.connectors.imap.client import create_imap_client
from app.connectors.imap.connector import ImapConnector
from app.connectors.type import ConnectorError
from app.database.database import session
from app.embeddings.model import Embedding
from app.keychain import keychain
from app.labels.model import MailLabel
from app.mails.extraction import extract, signals
from app.mails.model import Mail
from app.sorting.model import Decision
from app.sorting.service import sort_mails

logger = logging.getLogger("mailfilter.sync")


def now() -> datetime:
    return datetime.now(timezone.utc)


def import_start_date() -> date:
    return date.today() - timedelta(days=round(30.44 * config.INITIAL_IMPORT_MONTHS))


def connector_for(account: Account, imap_client_factory: Callable = create_imap_client) -> Connector:
    if account.type == "imap":
        return ImapConnector(account.config["server"], int(account.config.get("port", 993)), account.address,
                             keychain.read(account.id), imap_client_factory)
    raise ConnectorError(f"Type de boîte pas encore pris en charge : {account.type}")


def same_mail_key(message_id, when, sender_address, subject) -> tuple:
    """What says that a mail read again is one the app already has: its Message-ID, or,
    for a mail without one, its date, sender and subject."""
    if message_id:
        return (message_id,)
    if when is not None and when.tzinfo is not None:
        when = when.astimezone(timezone.utc).replace(tzinfo=None)   # as SQLite gives it back
    return ("", when, sender_address, subject)


class SyncService:
    def __init__(self, engine, imap_client_factory: Callable = create_imap_client):
        self.engine = engine
        self.imap_client_factory = imap_client_factory
        self._lock = threading.Lock()
        self.status = {"running": False, "started_at": None, "finished_at": None, "new_mails": 0, "errors": 0}

    # ------------------------------------------------------------ one account
    def sync_account(self, account_id: int) -> int:
        """Imports the new mails of an account. Returns the number of mails added."""
        added = 0
        with session(self.engine) as s:
            account = s.get(Account, account_id)
            if account is None:
                return 0
            try:
                connector = connector_for(account, self.imap_client_factory)
                cursor = dict(account.cursor or {})
                for batch in connector.new_mails(cursor, import_start_date()):
                    if batch.reset:
                        # The server renumbered the folder: its mails are not deleted, they wait
                        # to be found again under their new identifier.
                        s.exec(update(Mail).where(Mail.account_id == account.id,
                                                  Mail.source_folder == batch.folder)
                               .values(reimport_pending=True))
                    existing = set(s.exec(select(Mail.provider_id).where(
                        Mail.account_id == account.id,
                        Mail.provider_id.in_([m.provider_id for m in batch.mails]))).all())
                    waiting = self._waiting_mails(s, account.id, batch.folder)
                    for raw in batch.mails:
                        if raw.provider_id in existing:
                            continue
                        fields = extract(raw.content, raw.internal_date)
                        same = waiting.get(same_mail_key(fields["message_id"], fields["date"],
                                                         fields["sender_address"], fields["subject"]))
                        if same:
                            mail = same.pop(0)       # same row, same id: its labels stay attached
                            for name, value in fields.items():
                                setattr(mail, name, value)
                            mail.provider_id, mail.reimport_pending = raw.provider_id, False
                            s.add(mail)
                            continue
                        s.add(Mail(account_id=account.id, provider_id=raw.provider_id,
                                   source_folder=batch.folder, **fields))
                        added += 1
                    # Cursor saved after each batch: an interrupted sync resumes where it stopped
                    cursor[batch.folder] = batch.folder_cursor
                    account.cursor = dict(cursor)
                    s.add(account)
                    s.commit()
                # Every folder was read to its end: what still waits is no longer on the server.
                self._close_reimport(s, account.id)
                self._read_missing_signals(s, account.id, connector)
                account.status, account.error = "ok", None
            except (ConnectorError, keychain.KeychainError) as e:
                s.rollback()
                account.status, account.error = "error", str(e)
                logger.warning("Sync of account %s failed: %s", account.id, type(e).__name__)
            except Exception as e:  # network down, unexpected response…: the app must not crash
                s.rollback()
                account.status, account.error = "error", f"Erreur inattendue pendant la synchro ({type(e).__name__})."
                logger.exception("Sync of account %s: unexpected error", account.id)
            account.last_sync = now()
            s.add(account)
            s.commit()
            try:
                # Mails that could be imported are sorted even if the sync stopped on an error.
                sort_mails(s, account_id)
            except Exception:  # sorting must never make a sync fail
                s.rollback()
                logger.exception("Sorting after the sync of account %s failed", account_id)
        logger.info("Account %s synced: %d new mails", account_id, added)
        return added

    @staticmethod
    def _waiting_mails(s, account_id: int, folder: str) -> dict:
        """The mails of a folder waiting to be found again, by `same_mail_key`. Read from the
        database for each batch, so an interrupted re-import resumes at the next sync."""
        waiting = {}
        for mail in s.exec(select(Mail).where(Mail.account_id == account_id, Mail.source_folder == folder,
                                              Mail.reimport_pending).order_by(Mail.id)).all():
            key = same_mail_key(mail.message_id, mail.date, mail.sender_address, mail.subject)
            waiting.setdefault(key, []).append(mail)
        return waiting

    @staticmethod
    def _close_reimport(s, account_id: int) -> None:
        """Mails that were not found again: kept when they carry a label or a line of the
        journal (the user's work outlives the mail on the server), deleted otherwise."""
        gone = s.exec(select(Mail).where(Mail.account_id == account_id, Mail.reimport_pending)).all()
        if not gone:
            return
        ids = [m.id for m in gone]
        kept = set(s.exec(select(MailLabel.mail_id).where(MailLabel.mail_id.in_(ids))).all())
        kept |= set(s.exec(select(Decision.mail_id).where(Decision.mail_id.in_(ids))).all())
        for mail in gone:
            if mail.id in kept:
                mail.reimport_pending = False
                s.add(mail)
            else:
                s.exec(delete(Embedding).where(Embedding.mail_id == mail.id))
                s.delete(mail)
        s.commit()
        logger.info("Account %s: re-import closed, %d mails kept for their labels, %d removed",
                    account_id, len(kept), len(gone) - len(kept))

    @staticmethod
    def _read_missing_signals(s, account_id: int, connector: Connector) -> int:
        """Mails imported before the header signals existed (`list_unsubscribe` is None): their
        signal headers alone are read again on the server, read-only like everything else. A
        mail that is no longer there gets the values of a mail without these headers, so it
        is asked for once only."""
        mails = s.exec(select(Mail).where(Mail.account_id == account_id, Mail.list_unsubscribe.is_(None))).all()
        if not mails:
            return 0
        headers = connector.signal_headers([m.provider_id for m in mails])
        for mail in mails:
            for name, value in signals(headers.get(mail.provider_id, b"")).items():
                setattr(mail, name, value)
            s.add(mail)
        s.commit()
        logger.info("Account %s: header signals read for %d mails (%d no longer on the server)",
                    account_id, len(mails), len(mails) - len(headers))
        return len(mails)

    # ------------------------------------------------------------ all accounts
    def sync_all(self) -> dict:
        if not self._lock.acquire(blocking=False):
            return self.status  # a sync is already running
        try:
            self.status.update(running=True, started_at=now(), new_mails=0, errors=0)
            with session(self.engine) as s:
                ids = list(s.exec(select(Account.id)).all())
            for account_id in ids:
                self.status["new_mails"] += self.sync_account(account_id)
            with session(self.engine) as s:
                self.status["errors"] = len(s.exec(select(Account.id).where(Account.status == "error")).all())
            return self.status
        finally:
            self.status.update(running=False, finished_at=now())
            self._lock.release()

    def start_in_background(self) -> None:
        if not self.status["running"]:
            threading.Thread(target=self.sync_all, daemon=True).start()


async def sync_loop(service: SyncService, interval_s: float = config.SYNC_INTERVAL_S):
    """Background task: syncs every account, then waits `interval_s`, forever."""
    while True:
        try:
            await asyncio.to_thread(service.sync_all)
        except Exception:
            logger.exception("Sync loop: unexpected error")
        await asyncio.sleep(interval_s)
