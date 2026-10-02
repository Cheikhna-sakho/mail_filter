"""Builds mails.csv from a mailbox of the Enron corpus (maildir format): each mail keeps
the folder where its owner had filed it.

The corpus can be downloaded here (≈ 420 MB, 1.7 GB once extracted):
  https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz
  tar xzf enron_mail_20150507.tar.gz            # creates the maildir/ folder

Users with well-organised folders: williams-w3, farmer-d, lokay-m, kitchen-l, beck-s.
"""

import email
import email.policy
import email.utils
import os
import re
import sys

from app.dataset.csv_file import write_mails
from app.dataset.extraction import message_text
from app.dataset.selection import ambiguous_ids

# Non-thematic folders of Outlook / the Enron corpus
IGNORED_FOLDERS = {
    "inbox", "sent", "sent_items", "_sent_mail", "deleted_items", "all_documents",
    "discussion_threads", "notes_inbox", "calendar", "contacts", "drafts",
}


def read_mail(path, folder):
    with open(path, "rb") as f:
        msg = email.message_from_bytes(f.read(), policy=email.policy.default)
    try:
        sender_name, address = email.utils.parseaddr(str(msg.get("From", "")))
    except Exception:
        sender_name, address = "", ""
    if not sender_name:
        # Enron: the readable name is in X-From, e.g. "Lokay, Michelle </O=ENRON/OU=NA/...>"
        sender_name = re.sub(r"<[^>]*>", "", str(msg.get("X-From", ""))).strip().strip('"')
    try:
        when = email.utils.parsedate_to_datetime(str(msg.get("Date")))
        date, timestamp = when.strftime("%Y-%m-%d %H:%M"), when.timestamp()
    except Exception:
        date, timestamp = "", 0.0
    return {
        "message_id": str(msg.get("Message-ID", "")).strip() or f"{folder}:{os.path.basename(path)}",
        "folder": folder,
        "date": date,
        "sender_name": sender_name,
        "sender_address": address.lower(),
        "subject": str(msg.get("Subject", "")).strip(),
        "excerpt": message_text(msg),
        "_timestamp": timestamp,
    }


def build_from_enron(args):
    root = os.path.join(os.path.expanduser(args.maildir), args.user)
    if not os.path.isdir(root):
        sys.exit(f"Folder not found: {root}")

    # All mails of the thematic folders; subfolders are flattened
    # ("projects/alpha" becomes a folder in its own right).
    all_mails = []
    for folder_path, subfolders, files in os.walk(root):
        subfolders.sort()
        folder = os.path.relpath(folder_path, root).replace(os.sep, "/")
        if folder == "." or folder.lower() in IGNORED_FOLDERS:
            continue
        for name in files:
            all_mails.append(read_mail(os.path.join(folder_path, name), folder))

    ambiguous = ambiguous_ids(all_mails)

    by_folder, seen = {}, set()
    for m in sorted(all_mails, key=lambda m: -m["_timestamp"]):  # most recent first
        if m["message_id"] in ambiguous or m["message_id"] in seen:
            continue
        seen.add(m["message_id"])
        by_folder.setdefault(m["folder"], []).append(m)

    small = {d for d, ms in by_folder.items() if len(ms) < args.min_per_folder}
    final = []
    print(f"{'Folder':<40} {'kept':>7} {'total':>7}")
    for d in sorted(by_folder):
        if d in small:
            continue
        kept = by_folder[d][:args.max_per_folder]
        print(f"  {d:<38} {len(kept):>7} {len(by_folder[d]):>7}")
        final.extend(kept)

    write_mails(args.output, final)

    print(f"\n{len(final)} mails written to {args.output} ({len(by_folder) - len(small)} folders).")
    if ambiguous:
        print(f"  {len(ambiguous)} mails present in several folders were discarded.")
    if small:
        print(f"  Folders too small, skipped ({len(small)}): {', '.join(sorted(small))}")
    print("Next step: python3 -m app.main prepare --mails", args.output, "--generate-descriptions")
