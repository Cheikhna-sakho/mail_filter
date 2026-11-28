"""Known services: the sender's domain is in the table, so the mail gets the default label
of that service as a suggestion. Only for a sender the mailbox's own server authenticated.

This is not a contact rule: it proposes a topic label, and it only ever proposes
(DECISIONS.md, decisions 8 and 9).
"""

from typing import Optional, Union

from mailtext import AUTHENTICATED
from sqlmodel import Session, select

from app import config
from app.accounts.model import Account
from app.labels.defaults import DEFAULT_LABEL_TYPE, service_label_key
from app.labels.model import Label
from app.mails.model import Mail

from .type import (REASON_NOT_AUTHENTICATED, REASON_OTHER_SERVER, REASON_SERVER_NOT_CONFIRMED, Candidate,
                   Suggestion, Withheld)

SOURCE = "domain_table"


def untrusted_sender(mail: Mail, account: Optional[Account]) -> Optional[str]:
    """Why the From of this mail cannot be taken at its word (a REASON_*), or None when the
    mailbox's confirmed server says it authenticated the sender's domain."""
    if mail.sender_auth not in AUTHENTICATED:
        return REASON_NOT_AUTHENTICATED
    if account is None or not account.auth_server:
        return REASON_SERVER_NOT_CONFIRMED
    if (mail.auth_server or "") != account.auth_server:
        return REASON_OTHER_SERVER
    return None


def domain_suggestion(s: Session, mail: Mail, account: Optional[Account]) -> Union[Suggestion, Withheld, None]:
    """The label of the service this mail claims to come from.

    None when the domain is not in the table, or when the user did not keep the default
    label of that service. `Withheld` when there is such a label but the sender is not
    authenticated: a phishing mail in the name of a bank must not be suggested "Banque".
    The table has no confidence scale: it applies or not."""
    address = (mail.sender_address or "").strip().lower()
    key = service_label_key(address.rsplit("@", 1)[-1]) if "@" in address else None
    if key is None:
        return None
    label_id = s.exec(select(Label.id).where(Label.default_key == key, Label.type == DEFAULT_LABEL_TYPE)).first()
    if label_id is None:
        return None
    reason = untrusted_sender(mail, account)
    if reason is not None:
        return Withheld(DEFAULT_LABEL_TYPE, SOURCE, config.DOMAINS_VERSION, label_id, reason)
    return Suggestion(DEFAULT_LABEL_TYPE, SOURCE, config.DOMAINS_VERSION, [Candidate(label_id, 1.0)])
