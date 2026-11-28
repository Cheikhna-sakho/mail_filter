"""What the app works out about a mailbox from its mails."""

from typing import Dict, Optional, Tuple

from mailtext import AUTH_NONE
from sqlalchemy import func
from sqlmodel import Session, select

from app.mails.model import Mail


def detected_auth_servers(s: Session) -> Dict[int, Tuple[Optional[str], int, int]]:
    """For each mailbox, the server name found most often in the Authentication-Results
    headers of its mails: {account_id: (server, mails with this name, mails with a header)}.

    This is a guess to show the user, never used as it is: only the name they confirmed is
    trusted (`Account.auth_server`). Headers without a server name are counted in the
    total but cannot be the answer (server None when no header has a name): a name is what
    tells the user's server from another."""
    rows = s.exec(select(Mail.account_id, func.coalesce(Mail.auth_server, ""), func.count(Mail.id))
                  .where(Mail.sender_auth.is_not(None), Mail.sender_auth != AUTH_NONE)
                  .group_by(Mail.account_id, func.coalesce(Mail.auth_server, ""))).all()
    totals, best = {}, {}
    # most frequent first; on a tie, alphabetical order: the same answer at each call
    for account_id, server, count in sorted(rows, key=lambda row: (-row[2], row[1])):
        totals[account_id] = totals.get(account_id, 0) + count
        if server:
            best.setdefault(account_id, (server, count))
    return {account_id: (*best.get(account_id, (None, 0)), total) for account_id, total in totals.items()}
