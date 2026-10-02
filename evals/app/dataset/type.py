from typing import Dict, TypedDict


class Mail(TypedDict):
    """A row of mails.csv. `folder` is the expected answer: where the owner filed the mail."""
    message_id: str
    folder: str
    date: str               # "YYYY-MM-DD HH:MM", or "" if unknown
    sender_name: str
    sender_address: str
    subject: str
    excerpt: str


class FolderDescription(TypedDict):
    fr: str
    en: str


# A row of folders.csv per folder name.
FolderDescriptions = Dict[str, FolderDescription]
