"""Builds mails.csv from a mailbox of the Enron corpus (maildir format): each mail keeps
the folder where its owner had filed it.

The corpus is public and can be downloaded here (≈ 420 MB, 1.7 GB once extracted):
  https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz
  tar xzf enron_mail_20150507.tar.gz            # creates the maildir/ folder

Users with well-organised folders: williams-w3, farmer-d, lokay-m, kitchen-l, beck-s.
"""

import email
import email.policy
import os
import re
import sys

from app.dataset.csv_file import write_mails
from app.dataset.enron.manifest import manifest_rows, write_manifest
from app.dataset.extraction import dataset_row
from app.dataset.selection import finalize, print_summary

# Non-thematic folders of Outlook / the Enron corpus
IGNORED_FOLDERS = {
    "inbox", "sent", "sent_items", "_sent_mail", "deleted_items", "all_documents",
    "discussion_threads", "notes_inbox", "calendar", "contacts", "drafts",
}


def read_mail(path, folder):
    with open(path, "rb") as f:
        raw = f.read()
    row = dataset_row(raw, folder, fallback_id=f"{folder}:{os.path.basename(path)}")
    if not row["sender_name"]:
        # Enron: the readable name is in X-From, e.g. "Lokay, Michelle </O=ENRON/OU=NA/...>"
        headers = email.message_from_bytes(raw, policy=email.policy.default)
        row["sender_name"] = re.sub(r"<[^>]*>", "", str(headers.get("X-From", ""))).strip().strip('"')
    return row


def select_mails(maildir, user, max_per_folder, min_per_folder):
    """The mails of the dataset, each with the `path` of its file under `maildir`, and the stats."""
    root = os.path.join(maildir, user)
    if not os.path.isdir(root):
        sys.exit(f"Folder not found: {root}")

    # All mails of the thematic folders; subfolders are flattened
    # ("projects/alpha" becomes a folder in its own right).
    all_mails = []
    for folder_path, subfolders, files in os.walk(root):
        subfolders.sort()
        folder = os.path.relpath(folder_path, root).replace(os.sep, "/")
        if folder == "." or folder.split("/")[0].lower() in IGNORED_FOLDERS:
            continue
        for name in sorted(files):
            path = os.path.join(folder_path, name)
            all_mails.append(dict(read_mail(path, folder),
                                  path=os.path.relpath(path, maildir).replace(os.sep, "/")))
    return finalize(all_mails, max_per_folder, min_per_folder)


def build_from_enron(args):
    maildir = os.path.expanduser(args.maildir)
    output = args.output or os.path.join("datasets", f"enron-{args.user}", "mails.csv")
    final, stats = select_mails(maildir, args.user, args.max_per_folder, args.min_per_folder)
    write_mails(output, final)
    if args.manifest:
        write_manifest(os.path.join(os.path.dirname(output), "manifest.csv"), manifest_rows(final, maildir))
    print_summary(final, stats, output)
    print("Next step: python3 -m app.main prepare --dataset", os.path.dirname(output), "--generate-descriptions")
