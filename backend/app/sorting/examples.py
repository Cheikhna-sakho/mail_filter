"""Which labels count as examples: the ones the engine may learn from and copy."""

from sqlmodel import select

from app.labels.model import Label, MailLabel
from app.labels.type import VOTING_VALIDATIONS


def example_labels():
    """Query of the (MailLabel, Label) pairs that are examples: validated by the user, by a
    rule, by the thread or by the import of an existing folder. A label the engine validated
    on its own is left out, so that one mistake cannot feed the next ones (DECISIONS.md, 6)."""
    return (select(MailLabel, Label).join(Label, Label.id == MailLabel.label_id)
            .where(MailLabel.status == "validated", MailLabel.validated_by.in_(VOTING_VALIDATIONS)))
