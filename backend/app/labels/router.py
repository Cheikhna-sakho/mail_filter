"""Routes of the labels: the labels themselves, the default ones, the contact rules, and the
import of the existing folders on the welcome screen."""

from fastapi import APIRouter, HTTPException, Request
from sqlmodel import select

from app.database.database import session
from app.sorting.service import sort_mails

from . import service
from .defaults import DEFAULT_LABELS
from .model import ContactRule, Label
from .type import (ContactRuleCreated, ContactRuleOut, DefaultLabelOut, FolderOut, LabelChange, LabelOut,
                   NewContactRule, NewLabel, Onboarding, OnboardingResult)

router = APIRouter(tags=["labels"])


def _refuse(error: service.LabelError):
    raise HTTPException(error.status, str(error))


def _label_out(s, label_id: int) -> LabelOut:
    return next(out for out in service.label_outputs(s) if out.id == label_id)


def _get_label(s, label_id: int) -> Label:
    label = s.get(Label, label_id)
    if label is None:
        raise HTTPException(404, "Label introuvable.")
    return label


# ---------------------------------------------------------------- labels

@router.get("/labels", response_model=list[LabelOut])
def list_labels(request: Request):
    with session(request.app.state.engine) as s:
        return service.label_outputs(s)


@router.get("/labels/defaults", response_model=list[DefaultLabelOut])
def list_default_labels(request: Request):
    """The labels offered on the welcome screen, and which ones already exist."""
    with session(request.app.state.engine) as s:
        existing = {label.default_key: label for label in
                    s.exec(select(Label).where(Label.default_key.is_not(None))).all()}
    return [DefaultLabelOut(key=key, name=name, label_id=existing[key].id if key in existing else None,
                            label_name=existing[key].name if key in existing else None)
            for key, name in DEFAULT_LABELS.items()]


@router.post("/labels", response_model=LabelOut, status_code=201)
def add_label(data: NewLabel, request: Request):
    with session(request.app.state.engine) as s:
        try:
            label = service.create_label(s, data.type, data.name)
        except service.LabelError as e:
            _refuse(e)
        s.commit()
        return _label_out(s, label.id)


@router.patch("/labels/{label_id}", response_model=LabelOut)
def change_label(label_id: int, data: LabelChange, request: Request):
    """Renames a label. Its mode is not changed here: a label goes to automatic mode on its
    results, not on request (milestone 4)."""
    with session(request.app.state.engine) as s:
        label = _get_label(s, label_id)
        try:
            service.rename_label(s, label, data.name)
        except service.LabelError as e:
            _refuse(e)
        s.commit()
        return _label_out(s, label_id)


@router.delete("/labels/{label_id}", status_code=204)
def remove_label(label_id: int, request: Request):
    with session(request.app.state.engine) as s:
        service.delete_label(s, _get_label(s, label_id))
        s.commit()


# ---------------------------------------------------------------- contact rules

def _rule_out(rule: ContactRule, label: Label) -> dict:
    return dict(id=rule.id, label_id=rule.label_id, label=label.name, kind=rule.kind, value=rule.value)


@router.get("/contact-rules", response_model=list[ContactRuleOut])
def list_rules(request: Request):
    with session(request.app.state.engine) as s:
        rows = s.exec(select(ContactRule, Label).join(Label, Label.id == ContactRule.label_id)
                      .order_by(Label.name, ContactRule.kind, ContactRule.value)).all()
        return [ContactRuleOut(**_rule_out(rule, label)) for rule, label in rows]


@router.post("/contact-rules", response_model=ContactRuleCreated, status_code=201)
def add_rule(data: NewContactRule, request: Request):
    """A rule the user writes: from now on, and for the mails already imported that have no
    contact label yet, this sender means this label."""
    with session(request.app.state.engine) as s:
        try:
            rule = service.create_rule(s, data.label_id, data.kind, data.value)
        except service.LabelError as e:
            _refuse(e)
        s.commit()
        label = s.get(Label, rule.label_id)
        filed = sort_mails(s, again=True)["auto_filed"]
        offer = service.rule_offer(s, label, rule.value, kinds=("domain",)) if rule.kind == "address" else None
        return ContactRuleCreated(**_rule_out(rule, label), filed_mails=filed, next_offer=offer)


@router.delete("/contact-rules/{rule_id}", status_code=204)
def remove_rule(rule_id: int, request: Request):
    """Removes the rule. The labels it already put stay on their mails."""
    with session(request.app.state.engine) as s:
        rule = s.get(ContactRule, rule_id)
        if rule is None:
            raise HTTPException(404, "Règle introuvable.")
        s.delete(rule)
        s.commit()


# ---------------------------------------------------------------- welcome screen

@router.get("/folders", response_model=list[FolderOut])
def list_folders(request: Request):
    with session(request.app.state.engine) as s:
        return service.folder_outputs(s)


@router.post("/onboarding", response_model=OnboardingResult)
def onboard(data: Onboarding, request: Request):
    """The welcome screen in one request: the existing folders the user keeps become labels
    on their mails, the default labels ticked are created, then every mail is sorted again.
    All or nothing: a refused line leaves the database as it was. Can be sent again."""
    with session(request.app.state.engine) as s:
        created = imported = 0
        try:
            for choice in data.folders:
                _, new, count = service.import_folder(s, choice)
                created, imported = created + new, imported + count
            for choice in data.defaults:
                created += service.default_label(s, choice.key, choice.name)[1]
        except service.LabelError as e:
            s.rollback()
            _refuse(e)
        s.commit()
        counters = sort_mails(s, again=True)
        return OnboardingResult(labels_created=created, mails_imported=imported,
                                filed=counters["auto_filed"], proposed=counters["proposed"])
