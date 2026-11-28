"""What "one mail" means when the same message was imported more than once."""

from sqlalchemy import String, cast, func, literal
from sqlmodel import select

from .model import Mail


def unique_mail_ids():
    """Subquery of the ids of the mails to show and to sort: one per Message-ID, the copy
    with the smallest id (the first one imported, so the one that carries the labels when
    a later copy shows up). A mail without a Message-ID is always its own.

    The same message can be imported twice: present in two mailboxes, copied in two
    folders, or moved to another folder (DECISIONS.md, decision 10)."""
    key = func.coalesce(func.nullif(Mail.message_id, ""), literal("id:") + cast(Mail.id, String))
    return select(func.min(Mail.id)).group_by(key)
