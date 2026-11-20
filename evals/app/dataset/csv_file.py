"""Reading and writing the two CSV files of a dataset: mails.csv and folders.csv."""

import csv
import os
import sys
from typing import List, Optional

from .selection import SPLITS, assign_splits
from .type import FolderDescriptions, Mail

MAIL_FIELDS = ["message_id", "folder", "original_folder", "split", "date",
               "sender_name", "sender_address", "subject", "excerpt"]
FOLDER_FIELDS = ["folder", "type", "mail_count", "description_fr", "description_en"]
FOLDER_TYPES = ("contact", "topic")


def read_mails(path) -> List[Mail]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        mails = list(csv.DictReader(f))
    required = {"folder", "subject"}
    if not mails or not required <= set(mails[0].keys()):
        sys.exit(f"{path} must contain at least the columns: folder, subject "
                 "(and ideally date, sender_name, sender_address, excerpt).")
    for i, m in enumerate(mails):
        m.setdefault("message_id", "")
        if not m["message_id"]:
            m["message_id"] = f"row-{i + 2}"
        for c in ("sender_name", "sender_address", "excerpt", "date", "split", "original_folder"):
            m[c] = (m.get(c) or "").strip()
        m["sender_address"] = m["sender_address"].lower()
        m["folder"] = m["folder"].strip()
    mails = [m for m in mails if m["folder"]]
    if any(m["split"] not in SPLITS for m in mails):
        # Hand-written file without a split: the same temporal split as the builders
        assign_splits(mails)
    return mails


def write_mails(path, mails) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=MAIL_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(mails)


def read_folders(path) -> Optional[FolderDescriptions]:
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["folder"].strip(): {"fr": (r.get("description_fr") or "").strip(),
                                      "en": (r.get("description_en") or "").strip(),
                                      "type": folder_type(r.get("type"))}
                for r in csv.DictReader(f) if r.get("folder", "").strip()}


def folder_type(value) -> str:
    """"contact" (decided by who writes) or "topic" (decided by what the mail is about).
    Anything else, or nothing, is a topic folder: the cautious choice, no sender rule files into it."""
    value = (value or "").strip().lower()
    return value if value in FOLDER_TYPES else "topic"


def write_folders(path, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FOLDER_FIELDS)
        w.writeheader()
        w.writerows(rows)
