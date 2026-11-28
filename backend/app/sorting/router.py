"""Routes of the sorting: the mails waiting for the user ("À trier"), the user's decisions,
and the journal."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, or_
from sqlmodel import select

from app import config
from app.accounts.model import Account
from app.database.database import session
from app.labels.model import Label, MailLabel
from app.labels.service import LabelError, mail_label_outputs
from app.mails.model import Mail
from app.mails.service import unique_mail_ids

from .corrections import decide
from .model import Decision
from .type import DecisionOut, DecisionPage, ToSortMail, ToSortPage, UserDecision, UserDecisionResult

router = APIRouter(tags=["sorting"])


@router.get("/to-sort", response_model=ToSortPage)
def to_sort(request: Request, page: int = Query(1, ge=1)):
    """The mails waiting for the user: those with a suggestion, and those with no label at
    all, most recent first. A mail the user chose to ignore is not shown again."""
    proposed = select(MailLabel.mail_id).where(MailLabel.status == "proposed")
    validated = select(MailLabel.mail_id).where(MailLabel.status == "validated")
    ignored = select(Decision.mail_id).where(Decision.action == "ignored")
    conditions = [Mail.id.in_(unique_mail_ids()), Mail.id.not_in(ignored),
                  or_(Mail.id.in_(proposed), Mail.id.not_in(validated))]
    with session(request.app.state.engine) as s:
        total = s.exec(select(func.count()).select_from(Mail).where(*conditions)).one()
        rows = s.exec(select(Mail, Account.name).join(Account, Account.id == Mail.account_id).where(*conditions)
                      .order_by(Mail.date.desc().nulls_last(), Mail.id.desc())
                      .offset((page - 1) * config.PAGE_SIZE).limit(config.PAGE_SIZE)).all()
        labels = mail_label_outputs(s, [mail.id for mail, _ in rows])
    return ToSortPage(
        mails=[ToSortMail(id=m.id, account=account, date=m.date, sender_name=m.sender_name,
                          sender_address=m.sender_address, subject=m.subject, excerpt=m.excerpt,
                          suggestions=[x for x in labels.get(m.id, []) if x.status == "proposed"],
                          labels=[x for x in labels.get(m.id, []) if x.status == "validated"])
               for m, account in rows],
        total=total, page=page, page_size=config.PAGE_SIZE)


@router.post("/mails/{mail_id}/decision", response_model=UserDecisionResult)
def decide_mail(mail_id: int, data: UserDecision, request: Request):
    """The user puts a label on a mail, removes one, or leaves the mail without a label.
    Nothing changes on the mail server: a label only exists in the app."""
    with session(request.app.state.engine) as s:
        mail = s.get(Mail, mail_id)
        if mail is None:
            raise HTTPException(404, "Mail introuvable.")
        if data.action != "ignore" and data.label_id is None:
            raise HTTPException(400, "Il manque le label.")
        try:
            return decide(s, mail, data)
        except LabelError as e:
            s.rollback()
            raise HTTPException(e.status, str(e))


@router.get("/decisions", response_model=DecisionPage)
def list_decisions(request: Request, mail_id: Optional[int] = None, page: int = Query(1, ge=1)):
    """The journal: every decision of the engine and of the user, with its source. For one
    mail, in the order things happened; for all of them, the most recent first."""
    with session(request.app.state.engine) as s:
        query = select(Decision)
        if mail_id is not None:
            query = query.where(Decision.mail_id == mail_id)
        total = s.exec(select(func.count()).select_from(query.subquery())).one()
        order = Decision.id.asc() if mail_id is not None else Decision.id.desc()
        rows = s.exec(query.order_by(order).offset((page - 1) * config.PAGE_SIZE).limit(config.PAGE_SIZE)).all()
        ids = {i for d in rows for i in (d.predicted_label_id, d.chosen_label_id) if i is not None}
        names = dict(s.exec(select(Label.id, Label.name).where(Label.id.in_(ids))).all()) if ids else {}
    return DecisionPage(
        decisions=[DecisionOut(
            id=d.id, at=d.at, mail_id=d.mail_id, label_type=d.label_type, action=d.action, source=d.source,
            reason=d.reason, predicted_label_id=d.predicted_label_id,
            predicted_label=names.get(d.predicted_label_id), chosen_label_id=d.chosen_label_id,
            chosen_label=names.get(d.chosen_label_id), confidence=d.confidence,
            method_version=d.method_version, label_mode=d.label_mode, suggestions=d.suggestions or [])
            for d in rows],
        total=total, page=page, page_size=config.PAGE_SIZE)
