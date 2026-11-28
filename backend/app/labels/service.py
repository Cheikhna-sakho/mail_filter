"""Labels, contact rules and the import of existing folders."""

from typing import Dict, List, Optional, Tuple

from mailsort import sender_domain
from sqlalchemy import func
from sqlmodel import Session, delete, select

from app import config
from app.accounts.model import Account
from app.mails.model import Mail

from .defaults import DEFAULT_LABEL_TYPE, DEFAULT_LABELS, service_match
from .model import ContactRule, Label, MailLabel, now
from .type import FolderImport, FolderOut, LabelOut, MailLabelOut, RuleOffer


class LabelError(Exception):
    """A request that cannot be done, with a message in French shown as is."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not name:
        raise LabelError("Le nom du label est vide.")
    return name


# ---------------------------------------------------------------- labels

def label_outputs(s: Session) -> List[LabelOut]:
    counts: Dict[Tuple[int, str], int] = {
        (label_id, status): n for label_id, status, n in s.exec(
            select(MailLabel.label_id, MailLabel.status, func.count(MailLabel.id))
            .group_by(MailLabel.label_id, MailLabel.status)).all()}
    rules = dict(s.exec(select(ContactRule.label_id, func.count(ContactRule.id)).group_by(ContactRule.label_id)).all())
    return [LabelOut(id=label.id, type=label.type, name=label.name, mode=label.mode, default_key=label.default_key,
                     validated_mails=counts.get((label.id, "validated"), 0),
                     proposed_mails=counts.get((label.id, "proposed"), 0), rules=rules.get(label.id, 0))
            for label in s.exec(select(Label).order_by(Label.type, func.lower(Label.name))).all()]


def find_label(s: Session, type: str, name: str) -> Optional[Label]:
    return s.exec(select(Label).where(Label.type == type, func.lower(Label.name) == name.lower())).first()


def create_label(s: Session, type: str, name: str) -> Label:
    name = clean_name(name)
    if find_label(s, type, name) is not None:
        raise LabelError("Ce label existe déjà.", 409)
    label = Label(type=type, name=name)
    s.add(label)
    s.flush()
    return label


def rename_label(s: Session, label: Label, name: str) -> Label:
    name = clean_name(name)
    other = find_label(s, label.type, name)
    if other is not None and other.id != label.id:
        raise LabelError("Un autre label porte déjà ce nom.", 409)
    label.name = name
    s.add(label)
    return label


def delete_label(s: Session, label: Label) -> None:
    """Removes the label, its rules and what it put on the mails. The lines of the journal
    stay: it is append-only, they keep the id of a label that no longer exists."""
    s.exec(delete(ContactRule).where(ContactRule.label_id == label.id))
    s.exec(delete(MailLabel).where(MailLabel.label_id == label.id))
    s.delete(label)


def default_label(s: Session, key: str, name: Optional[str] = None) -> Tuple[Label, bool]:
    """The label of a default key, created if needed: (label, created). A label that already
    has this name (an imported folder called "Factures") becomes the default one."""
    if key not in DEFAULT_LABELS:
        raise LabelError(f"Label par défaut inconnu : {key}")
    label = s.exec(select(Label).where(Label.default_key == key)).first()
    if label is not None:
        return label, False
    name = clean_name(name or DEFAULT_LABELS[key])
    label = find_label(s, DEFAULT_LABEL_TYPE, name)
    created = label is None
    if label is None:
        label = Label(type=DEFAULT_LABEL_TYPE, name=name)
    elif label.default_key is not None:
        raise LabelError(f"Le nom « {name} » est déjà celui d'un autre label par défaut.", 409)
    label.default_key = key
    s.add(label)
    s.flush()
    return label, created


def mail_label_outputs(s: Session, mail_ids: List[int]) -> Dict[int, List[MailLabelOut]]:
    """The labels of these mails that are proposed or validated, in the order they were
    written (for a suggestion: the deciding one first)."""
    rows = s.exec(select(MailLabel, Label, Mail.sender_address).join(Label, Label.id == MailLabel.label_id)
                  .join(Mail, Mail.id == MailLabel.mail_id)
                  .where(MailLabel.mail_id.in_(mail_ids), MailLabel.status.in_(("proposed", "validated")))
                  .order_by(MailLabel.id)).all()
    outputs: Dict[int, List[MailLabelOut]] = {}
    for row, label, sender in rows:
        detail = None
        if row.source == "domain_table" and "@" in (sender or ""):
            match = service_match(sender.rsplit("@", 1)[-1])
            detail = match[0] if match else None
        outputs.setdefault(row.mail_id, []).append(MailLabelOut(
            label_id=label.id, label=label.name, label_type=label.type, status=row.status, source=row.source,
            detail=detail, confidence=row.confidence if row.source == "history" else None))
    return outputs


# ---------------------------------------------------------------- contact rules

def create_rule(s: Session, label_id: int, kind: str, value: str) -> ContactRule:
    label = s.get(Label, label_id)
    if label is None:
        raise LabelError("Label introuvable.", 404)
    if label.type != "contact":
        raise LabelError("Une règle d'expéditeur ne peut désigner qu'un label de contact.")
    value = value.strip().lower()
    if kind == "address":
        if value.count("@") != 1 or value.startswith("@") or value.endswith("@") or " " in value:
            raise LabelError("Adresse invalide.")
    else:
        value = value.lstrip("@")
        if "@" in value or "." not in value or " " in value:
            raise LabelError("Domaine invalide.")
        if not sender_domain("x@" + value):
            raise LabelError("Ce domaine est une messagerie grand public : il ne désigne pas un expéditeur. "
                             "Crée plutôt une règle sur l'adresse.")
    if s.exec(select(ContactRule).where(ContactRule.kind == kind, ContactRule.value == value)).first():
        raise LabelError("Une règle existe déjà pour cet expéditeur.", 409)
    rule = ContactRule(label_id=label_id, kind=kind, value=value)
    s.add(rule)
    s.flush()
    return rule


def rule_offer(s: Session, label: Label, address: str, kinds=("address", "domain")) -> Optional[RuleOffer]:
    """The first rule worth offering for this sender and this contact label: its address,
    then its domain (never a webmail), unless a rule already covers it."""
    address = (address or "").strip().lower()
    if label.type != "contact" or "@" not in address:
        return None
    for kind, value in (("address", address), ("domain", sender_domain(address))):
        if kind not in kinds or not value:
            continue
        if s.exec(select(ContactRule.id).where(ContactRule.kind == kind, ContactRule.value == value)).first() is None:
            return RuleOffer(label_id=label.id, kind=kind, value=value)
    return None


# ---------------------------------------------------------------- existing folders

def is_inbox(folder: str) -> bool:
    return folder.strip().lower() in config.INBOX_FOLDER_NAMES


def folder_outputs(s: Session) -> List[FolderOut]:
    """The folders the mails were imported from, except the inbox: what the user already
    filed by hand, offered as labels on the welcome screen."""
    rows = s.exec(select(Mail.account_id, Account.name, Mail.source_folder, func.count(Mail.id))
                  .join(Account, Account.id == Mail.account_id)
                  .group_by(Mail.account_id, Account.name, Mail.source_folder)
                  .order_by(Mail.account_id, func.count(Mail.id).desc(), Mail.source_folder)).all()
    imported = {(account_id, folder): label_id for account_id, folder, label_id in s.exec(
        select(Mail.account_id, Mail.source_folder, func.min(MailLabel.label_id))
        .join(MailLabel, MailLabel.mail_id == Mail.id).where(MailLabel.source == "import")
        .group_by(Mail.account_id, Mail.source_folder)).all()}
    return [FolderOut(account_id=account_id, account=account, folder=folder, mail_count=count,
                      label_id=imported.get((account_id, folder)))
            for account_id, account, folder, count in rows if folder and not is_inbox(folder)]


def import_folder(s: Session, choice: FolderImport) -> Tuple[Label, bool, int]:
    """The mails of a folder get its label, as the user's own filing (`validated_by =
    import`: an example, like a label put by hand). Returns (label, created, mails labelled).

    When the same message has several rows, the label goes on the one the app shows and
    sorts (the smallest id of its Message-ID), wherever the folder copy is."""
    if is_inbox(choice.folder):
        raise LabelError("La boîte de réception n'est pas un dossier de rangement.")
    mails = s.exec(select(Mail.id, Mail.message_id).where(Mail.account_id == choice.account_id,
                                                          Mail.source_folder == choice.folder)).all()
    if not mails:
        raise LabelError(f"Dossier introuvable ou vide : {choice.folder}", 404)
    name = clean_name(choice.name)
    label = find_label(s, choice.type, name)
    created = label is None
    if label is None:
        label = Label(type=choice.type, name=name)
        s.add(label)
        s.flush()
    message_ids = [message_id for _, message_id in mails if message_id]
    first_row = dict(s.exec(select(Mail.message_id, func.min(Mail.id)).where(Mail.message_id.in_(message_ids))
                            .group_by(Mail.message_id)).all()) if message_ids else {}
    targets = {first_row.get(message_id, mail_id) if message_id else mail_id for mail_id, message_id in mails}
    already = set(s.exec(select(MailLabel.mail_id).where(MailLabel.label_id == label.id,
                                                         MailLabel.mail_id.in_(targets))).all())
    when = now()
    for mail_id in sorted(targets - already):
        s.add(MailLabel(mail_id=mail_id, label_id=label.id, source="import", status="validated",
                        validated_by="import", decided_at=when))
    s.flush()
    return label, created, len(targets - already)
