"""/mails routes: the list of imported mails, across all mailboxes."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, or_
from sqlmodel import select

from app import config
from app.accounts.model import Account
from app.database.database import session
from app.labels.model import MailLabel
from app.labels.service import mail_label_outputs

from .model import Mail
from .service import unique_mail_ids
from .type import MailOut, MailPage

router = APIRouter(tags=["mails"])


@router.get("/mails", response_model=MailPage)
def list_mails(request: Request, view: str = "date", q: Optional[str] = None,
               label_id: Optional[int] = None, page: int = Query(1, ge=1)):
    """`label_id`: only the mails that carry this label, validated."""
    if view != "date":
        raise HTTPException(400, "Seule la vue par date est disponible pour l'instant.")

    # The same mail imported several times (same Message-ID) is shown only once.
    conditions = [Mail.id.in_(unique_mail_ids())]
    if label_id is not None:
        conditions.append(Mail.id.in_(select(MailLabel.mail_id).where(MailLabel.label_id == label_id,
                                                                      MailLabel.status == "validated")))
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
        labels = mail_label_outputs(s, [m.id for m, _ in rows])
    return MailPage(
        mails=[MailOut(id=m.id, account_id=m.account_id, account=account_name, date=m.date,
                       sender_name=m.sender_name, sender_address=m.sender_address,
                       subject=m.subject, excerpt=m.excerpt, source_folder=m.source_folder,
                       labels=labels.get(m.id, []))
               for m, account_name in rows],
        total=total, page=page, page_size=config.PAGE_SIZE)
