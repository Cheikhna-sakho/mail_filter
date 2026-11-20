"""Step 1: the discussion thread. A reply gets the labels of the mail it answers."""

from typing import List

from mailsort import TOP_N
from sqlmodel import Session

from app import config
from app.labels.model import MailLabel
from app.labels.type import LABEL_TYPES
from app.mails.model import Mail

from .examples import example_labels
from .type import Candidate, Suggestion


def parent_ids(mail: Mail) -> List[str]:
    """Message-IDs of the mails this one answers, the closest first: In-Reply-To, then the
    References from the last to the first."""
    ids = (mail.in_reply_to or "").split() + list(reversed((mail.references or "").split()))
    return [i for n, i in enumerate(ids) if i and i != mail.message_id and i not in ids[:n]]


def thread_suggestions(s: Session, mail: Mail) -> List[Suggestion]:
    """For each label type, the labels of the closest parent that has some. Only example
    labels are copied (see examples.py): an automatic filing does not spread along a thread."""
    ids = parent_ids(mail)
    if not ids:
        return []
    rows = s.exec(example_labels().join(Mail, Mail.id == MailLabel.mail_id)
                  .where(Mail.message_id.in_(ids), Mail.id != mail.id)
                  .add_columns(Mail.message_id).order_by(MailLabel.label_id)).all()
    suggestions = []
    for label_type in LABEL_TYPES:
        for parent in ids:
            label_ids = list(dict.fromkeys(ml.label_id for ml, label, message_id in rows
                                           if message_id == parent and label.type == label_type))
            if label_ids:
                suggestions.append(Suggestion(label_type, "thread", config.THREAD_VERSION,
                                              [Candidate(i, 1.0) for i in label_ids[:TOP_N]]))
                break
    return suggestions
