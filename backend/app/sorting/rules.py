"""Step 2: sender rules. A known address, otherwise its domain, means one contact label.

Rules only exist for contact labels: who writes says nothing sure about the topic. In the
evals, sender rules deciding topic folders were the weak stage of the cascade (spec.md,
"What the evals show").
"""

from typing import Optional

from mailsort import sender_domain
from sqlmodel import Session, select

from app import config
from app.labels.model import ContactRule, Label
from app.mails.model import Mail

from .type import Candidate, Suggestion


def rule_suggestion(s: Session, mail: Mail) -> Optional[Suggestion]:
    """The contact label of the sender, by exact address first, then by domain (never for a
    consumer webmail: see mailsort.WEBMAILS). A rule has no confidence scale: it applies or not."""
    address = (mail.sender_address or "").strip().lower()
    if not address:
        return None
    for kind, value in (("address", address), ("domain", sender_domain(address))):
        if not value:
            continue
        label_id = s.exec(select(ContactRule.label_id).join(Label, Label.id == ContactRule.label_id)
                          .where(ContactRule.kind == kind, ContactRule.value == value,
                                 Label.type == "contact")).first()
        if label_id is not None:
            return Suggestion("contact", "rule", f"{config.RULES_VERSION}|{kind}", [Candidate(label_id, 1.0)])
    return None
