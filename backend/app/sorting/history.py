"""Step 3: history. The older mails that look most like this one vote for their label.

The vote is the one the evals measure (shared/mailsort). What is specific to the app is
here: which mails may vote.
"""

from typing import Optional

import numpy as np
from mailsort import K_NEIGHBORS, TOP_N, vote_shares
from sqlmodel import Session

from app import config
from app.embeddings.model import Embedding
from app.embeddings.store import from_blob
from app.labels.model import Label, MailLabel
from app.mails.model import Mail

from .examples import example_labels
from .type import Candidate, Suggestion


def history_version(model: str) -> str:
    return f"{config.HISTORY_VERSION}|{model}|k{K_NEIGHBORS}|floor{config.HISTORY_MIN_SIMILARITY:.2f}"


def history_suggestion(s: Session, mail: Mail, label_type: str, model: str) -> Optional[Suggestion]:
    """Up to TOP_N labels of `label_type` for the mail, from its nearest neighbors.

    A mail may vote when it is strictly older than this one, has a vector of the same
    model, and carries an example label of this type (see examples.py: never a label the
    engine validated on its own). No vector for this mail, no date, or no such neighbor:
    no suggestion."""
    own = s.get(Embedding, (mail.id, model))
    if own is None or mail.date is None:
        return None
    rows = s.exec(example_labels().join(Mail, Mail.id == MailLabel.mail_id)
                  .join(Embedding, Embedding.mail_id == Mail.id)
                  .where(Label.type == label_type, Embedding.model == model,
                         Mail.id != mail.id, Mail.date < mail.date)
                  .with_only_columns(MailLabel.label_id, Embedding.vector)
                  # most recent first: the order that decides between two copies of one mail
                  .order_by(Mail.date.desc(), Mail.id.desc(), MailLabel.label_id)).all()
    if not rows:
        return None
    matrix = np.stack([from_blob(vector) for _, vector in rows]).astype(np.float64)
    query = from_blob(own.vector).astype(np.float64)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
    similarities = (matrix @ query) / np.where(norms == 0, 1.0, norms)
    shares = vote_shares(zip(similarities.tolist(), (label_id for label_id, _ in rows)),
                         K_NEIGHBORS, config.HISTORY_MIN_SIMILARITY)
    if not shares:
        return None
    # The confidence of a label is its share of the votes; only the first one is ever
    # compared with the automatic filing threshold.
    return Suggestion(label_type, "history", history_version(model),
                      [Candidate(label_id, share) for label_id, share in shares[:TOP_N]])
