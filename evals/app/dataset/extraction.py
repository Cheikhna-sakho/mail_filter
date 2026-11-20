"""From a raw message to the fields kept in the dataset.

The implementation is `shared/mailtext`, the one the backend uses when it imports a mail:
the evals measure exactly the text the app produces. Do not re-implement it here.
"""

from mailtext import extract, html_to_text, message_text

__all__ = ["extract", "html_to_text", "message_text", "dataset_row"]


def dataset_row(raw: bytes, folder: str, fallback_id: str) -> dict:
    """A row of mails.csv from a raw mail. The date is written in UTC so that dates of
    different senders compare correctly ("older than" is a string comparison)."""
    fields = extract(raw)
    return {
        "message_id": fields["message_id"] or fallback_id,
        "folder": folder,
        "date": fields["date"].strftime("%Y-%m-%d %H:%M") if fields["date"] else "",
        "sender_name": fields["sender_name"],
        "sender_address": fields["sender_address"],
        "subject": fields["subject"],
        "excerpt": fields["excerpt"],
    }
