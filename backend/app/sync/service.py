"""Mailbox sync: initial then incremental import, periodic background task.

Logs only contain identifiers and counters, never mail content.
"""

import asyncio
import logging
import threading
from datetime import date, datetime, timedelta, timezone
from typing import Callable

from sqlmodel import delete, select

from app import config
from app.accounts.model import Account
from app.connectors.base import Connector
from app.connectors.imap.client import create_imap_client
from app.connectors.imap.connector import ImapConnector
from app.connectors.type import ConnectorError
from app.database.database import session
from app.keychain import keychain
from app.mails.extraction import extract
from app.mails.model import Mail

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
                        s.exec(delete(Mail).where(Mail.account_id == account.id, Mail.source_folder == batch.folder))
                    existing = set(s.exec(select(Mail.provider_id).where(
                        Mail.account_id == account.id,
                        Mail.provider_id.in_([m.provider_id for m in batch.mails]))).all())
                    for raw in batch.mails:
                        if raw.provider_id in existing:
                            continue
                        s.add(Mail(account_id=account.id, provider_id=raw.provider_id,
                                   source_folder=batch.folder, **extract(raw.content, raw.internal_date)))
                        added += 1
                    # Cursor saved after each batch: an interrupted sync resumes where it stopped
                    cursor[batch.folder] = batch.folder_cursor
                    account.cursor = dict(cursor)
                    s.add(account)
                    s.commit()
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
        logger.info("Account %s synced: %d new mails", account_id, added)
        return added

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
