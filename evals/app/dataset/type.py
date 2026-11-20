from typing import Dict, TypedDict


class Mail(TypedDict):
    """A row of mails.csv. `folder` is the expected answer: where the owner filed the mail,
    or config.NO_FOLDER when the right answer is to leave the mail "to sort"."""
    message_id: str
    folder: str
    original_folder: str    # NO_FOLDER mails only: the folder they really come from
    split: str              # "history" (never tested), "validation" or "test": see selection.py
    date: str               # UTC "YYYY-MM-DD HH:MM", or "" if unknown
    sender_name: str
    sender_address: str
    subject: str
    excerpt: str


class FolderDescription(TypedDict):
    fr: str
    en: str
    type: str               # "contact" or "topic", declared by the owner of the mailbox


# A row of folders.csv per folder name.
FolderDescriptions = Dict[str, FolderDescription]
