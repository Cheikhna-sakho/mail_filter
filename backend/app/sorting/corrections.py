"""What the user decides about a mail: the labels change, and the journal gets one line per
decision, with the prediction as it was at that time."""

from typing import List, Optional

from sqlmodel import Session, select

from app.labels.model import Label, MailLabel, now
from app.labels.service import LabelError, mail_label_outputs, rule_offer
from app.labels.type import LABEL_TYPES
from app.mails.model import Mail

from .model import Decision
from .type import UserDecision, UserDecisionResult

# Validations the user's choice of another label replaces: the engine's own filings.
ENGINE_VALIDATIONS = ("rule", "thread", "auto")


def last_prediction(s: Session, mail_id: int, label_type: str) -> Optional[Decision]:
    """What the engine last predicted for this mail and this label type, if anything."""
    return s.exec(select(Decision).where(Decision.mail_id == mail_id, Decision.label_type == label_type,
                                         Decision.action.in_(("proposed", "auto_filed")))
                  .order_by(Decision.id.desc())).first()


def _journal(s: Session, mail_id: int, label_type: str, action: str, prediction: Optional[Decision],
             chosen_label_id: Optional[int] = None) -> Decision:
    """A line for a user decision. It repeats the prediction it answers (label, source,
    confidence, version, mode), so that the line can be read alone later; with no
    prediction, the source is the user."""
    if prediction is None:
        decision = Decision(mail_id=mail_id, label_type=label_type, source="user", action=action,
                            chosen_label_id=chosen_label_id)
    else:
        decision = Decision(
            mail_id=mail_id, label_type=label_type, predicted_label_id=prediction.predicted_label_id,
            suggestions=list(prediction.suggestions or []), source=prediction.source,
            confidence=prediction.confidence, method_version=prediction.method_version,
            label_mode=prediction.label_mode, threshold=prediction.threshold, action=action,
            chosen_label_id=chosen_label_id)
    s.add(decision)
    return decision


def _labels_of(s: Session, mail_id: int, label_type: str) -> List[MailLabel]:
    return list(s.exec(select(MailLabel).join(Label, Label.id == MailLabel.label_id)
                       .where(MailLabel.mail_id == mail_id, Label.type == label_type)).all())


def decide(s: Session, mail: Mail, data: UserDecision) -> UserDecisionResult:
    """Applies one decision of the user to a mail and commits.

    label   the label is validated by the user (an example from now on). The other
            suggestions of its type are rejected, and so is a label of that type the engine
            had filed on its own; labels the user put or imported are kept.
            Journal: accepted (it was the prediction), corrected (the prediction was another
            label) or filed (there was no prediction).
    remove  the label is rejected: it will not be proposed again for this mail.
    ignore  the mail leaves "to sort" without a label; its suggestions stay as they are."""
    offer = None
    if data.action == "ignore":
        for label_type in LABEL_TYPES:
            if not any(row.status == "validated" for row in _labels_of(s, mail.id, label_type)):
                _journal(s, mail.id, label_type, "ignored", last_prediction(s, mail.id, label_type))
    else:
        label = s.get(Label, data.label_id) if data.label_id is not None else None
        if label is None:
            raise LabelError("Label introuvable.", 404)
        rows = _labels_of(s, mail.id, label.type)
        own = next((row for row in rows if row.label_id == label.id), None)
        prediction = last_prediction(s, mail.id, label.type)
        when = now()
        if data.action == "label":
            for row in rows:
                if row is not own and (row.status == "proposed" or (
                        row.status == "validated" and row.validated_by in ENGINE_VALIDATIONS)):
                    row.status, row.validated_by, row.decided_at = "rejected", None, when
                    s.add(row)
            if own is None:
                own = MailLabel(mail_id=mail.id, label_id=label.id, source="user")
            own.status, own.validated_by, own.decided_at = "validated", "user", when
            s.add(own)
            if prediction is None or prediction.predicted_label_id is None:
                action = "filed"
            else:
                action = "accepted" if prediction.predicted_label_id == label.id else "corrected"
            _journal(s, mail.id, label.type, action, prediction, chosen_label_id=label.id)
            offer = rule_offer(s, label, mail.sender_address)
        else:
            if own is None or own.status == "rejected":
                raise LabelError("Ce label n'est pas sur ce mail.", 404)
            own.status, own.validated_by, own.decided_at = "rejected", None, when
            s.add(own)
            # only a line about the prediction when the label removed is the one predicted
            about = prediction if prediction is not None and prediction.predicted_label_id == label.id else None
            _journal(s, mail.id, label.type, "rejected", about)
    s.commit()
    return UserDecisionResult(mail_id=mail.id, labels=mail_label_outputs(s, [mail.id]).get(mail.id, []),
                              rule_offer=offer)
