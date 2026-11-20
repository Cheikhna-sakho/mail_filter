"""Small builders shared by the tests. No network, no file outside a temporary folder."""

from app import config


def mail(folder, sender="a@exemple.fr", date="2026-01-01 09:00", subject="", excerpt="", message_id=None, split=""):
    mail.counter = getattr(mail, "counter", 0) + 1
    return {"message_id": message_id or f"<m{mail.counter}@test>", "folder": folder, "original_folder": "",
            "split": split, "date": date, "sender_name": "", "sender_address": sender,
            "subject": subject, "excerpt": excerpt}


def answer(pred, confidence=1.0):
    return {"pred": pred, "confidence": confidence, "tokens_in": 0, "tokens_out": 0, "ms": 10}


NONE = config.NO_FOLDER
