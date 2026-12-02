"""Builds the demo database from scratch: `python -m captures.seed` (from backend/).

Writes the rows an import would have written (accounts, mails with their source folder and
header signals), and nothing else: no label, no rule, no decision. Labels are then created
by the app itself, when the capture script goes through the welcome screen.
"""

import os
from datetime import datetime, timedelta, timezone

from mailsort import sender_domain
from mailtext import AUTH_DMARC, AUTH_NONE

from app import config
from app.accounts.model import Account
from app.database.database import create_db_engine, session
from app.mails.model import Mail

from .demo_app import demo_db_path
from .demo_data import ACCOUNTS, demo_mails


def _check_fictional(address: str) -> None:
    if not sender_domain(address).endswith(".example"):
        raise SystemExit(f"Demo data must stay fictional: {address} is not on a .example domain.")


def demo_now() -> datetime:
    """The moment the demo mailboxes were "last read": every date is counted back from it.
    `MAILFILTER_DEMO_NOW` (ISO, UTC) pins it, so the capture script can show the same hours
    whatever the time it runs at."""
    pinned = os.environ.get("MAILFILTER_DEMO_NOW")
    now = datetime.fromisoformat(pinned.replace("Z", "+00:00")) if pinned else datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).replace(second=0, microsecond=0)


def seed() -> int:
    path = demo_db_path()
    for leftover in (path, path.with_name(path.name + "-wal"), path.with_name(path.name + "-shm")):
        leftover.unlink(missing_ok=True)
    engine = create_db_engine(path)
    now = demo_now()

    with session(engine) as s:
        accounts = {}
        for key, (name, address, server, _) in ACCOUNTS.items():
            _check_fictional(address)
            account = Account(type="imap", address=address, name=name, status="ok",
                              config={"server": server, "port": 993}, last_sync=now)
            s.add(account)
            s.flush()
            accounts[key] = account

        mails = demo_mails()
        message_ids = {m.key: f"<demo-{m.key}@{sender_domain(m.sender_address)}>" for m in mails if m.key}
        for uid, m in enumerate(mails, 1):
            _check_fictional(m.sender_address)
            account = accounts[m.account]
            parent = message_ids.get(m.reply_to) if m.reply_to else None
            s.add(Mail(
                account_id=account.id,
                provider_id=f"{m.folder}:1:{uid}",
                message_id=message_ids.get(m.key) or f"<demo-{uid}@{sender_domain(m.sender_address)}>",
                in_reply_to=parent,
                references=parent,
                date=now - timedelta(minutes=m.minutes_ago),
                sender_name=m.sender_name,
                sender_address=m.sender_address,
                recipients=account.address,
                subject=m.subject,
                excerpt=m.excerpt[:config.EXCERPT_LENGTH],
                source_folder=m.folder,
                list_unsubscribe=m.list_unsubscribe,
                sender_auth=AUTH_DMARC if m.authenticated else AUTH_NONE,
                auth_server=ACCOUNTS[m.account][3] if m.authenticated else "",
            ))
        s.commit()
    engine.dispose()
    return len(mails)


if __name__ == "__main__":
    print(f"Demo database: {seed()} fictional mails in {demo_db_path()}")
