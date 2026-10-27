"""/mails routes: the list of imported mails, across all mailboxes."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import String, cast, func, literal, or_
from sqlmodel import select

from app import config
from app.accounts.model import Account
from app.database.database import session

from .model import Mail
from .type import MailOut, MailPage

router = APIRouter(tags=["mails"])


@router.get("/mails", response_model=MailPage)
def list_mails(request: Request, view: str = "date", q: Optional[str] = None,
               page: int = Query(1, ge=1)):
    if view != "date":
        raise HTTPException(400, "Seule la vue par date est disponible pour l'instant.")

    # The same mail present in several mailboxes (same Message-ID) is shown only once:
    # the copy with the smallest id is kept.
    key = func.coalesce(func.nullif(Mail.message_id, ""), literal("id:") + cast(Mail.id, String))
    unique_ids = select(func.min(Mail.id)).group_by(key)
    conditions = [Mail.id.in_(unique_ids)]
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        conditions.append(or_(Mail.subject.like(pattern), Mail.sender_name.like(pattern),
                              Mail.sender_address.like(pattern), Mail.excerpt.like(pattern)))

    with session(request.app.state.engine) as s:
        total = s.exec(select(func.count()).select_from(Mail).where(*conditions)).one()
        rows = s.exec(
            select(Mail, Account.name).join(Account, Account.id == Mail.account_id).where(*conditions)
            .order_by(Mail.date.desc().nulls_last(), Mail.id.desc())
            .offset((page - 1) * config.PAGE_SIZE).limit(config.PAGE_SIZE)
        ).all()
    return MailPage(
        mails=[MailOut(id=m.id, account_id=m.account_id, account=account_name, date=m.date,
                       sender_name=m.sender_name, sender_address=m.sender_address,
                       subject=m.subject, excerpt=m.excerpt, source_folder=m.source_folder)
               for m, account_name in rows],
        total=total, page=page, page_size=config.PAGE_SIZE)
