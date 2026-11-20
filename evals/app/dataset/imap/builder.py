"""Builds mails.csv from the mails that are ALREADY FILED in the folders (or Gmail labels)
of a real mailbox.

These mails are the "expected answers": the evals check whether each method puts a mail
back into the folder where its owner filed it.

Nothing is modified in the mailbox: folders are opened read-only and read with BODY.PEEK.
The password is prompted for on the keyboard (or read from the IMAP_PASSWORD variable).
"""

import getpass
import imaplib
import os
import re
import sys

from app import config
from app.dataset.csv_file import write_mails
from app.dataset.extraction import dataset_row
from app.dataset.selection import finalize, print_summary

from .folders import is_system_folder, list_folders, quote


def export_folder(imap, imap_name, readable_name, maximum):
    typ, _ = imap.select(quote(imap_name), readonly=True)
    if typ != "OK":
        print(f"  ! unable to open \"{readable_name}\", skipped")
        return []
    typ, data = imap.uid("search", None, "ALL")
    uids = data[0].split() if typ == "OK" and data and data[0] else []
    uids = uids[-maximum:]  # the most recent ones
    mails = []
    for uid in uids:
        typ, size = imap.uid("fetch", uid, "(RFC822.SIZE)")
        m = re.search(rb"RFC822\.SIZE (\d+)", size[0] if size and size[0] else b"")
        query = "(BODY.PEEK[HEADER])" if m and int(m.group(1)) > config.MAX_MESSAGE_SIZE else "(BODY.PEEK[])"
        typ, data = imap.uid("fetch", uid, query)
        raw = next((d[1] for d in data if isinstance(d, tuple)), None)
        if not raw:
            continue
        mails.append(dataset_row(raw, readable_name, fallback_id=f"{readable_name}:{uid.decode()}"))
    return mails


def choose_folders(all_folders, wanted_names):
    """[(imap_name, readable_name)] : the requested folders, or every non-system folder."""
    if not wanted_names:
        return [(n, r) for n, r, fl in all_folders if not is_system_folder(r, fl)]
    wanted = [d.strip() for d in wanted_names.split(",") if d.strip()]
    by_name = {readable: imap_name for imap_name, readable, _ in all_folders}
    chosen = []
    for d in wanted:
        if d in by_name:
            chosen.append((by_name[d], d))
        else:
            print(f"  ! folder \"{d}\" not found (check with --list)")
    return chosen


def build_from_imap(args):
    password = os.environ.get("IMAP_PASSWORD") or getpass.getpass(f"IMAP password for {args.user}: ")
    print(f"Connecting to {args.server}…")
    imap = imaplib.IMAP4_SSL(args.server, args.port)
    try:
        imap.login(args.user, password)
    except imaplib.IMAP4.error as e:
        sys.exit(f"Login refused: {e}\n(Gmail: use an app password, see README.)")

    all_folders = list_folders(imap)
    if args.list:
        print("\nFolders found (* = ignored by default):")
        for imap_name, readable, flags in all_folders:
            print(f"  {'*' if is_system_folder(readable, flags) else ' '} {readable}")
        imap.logout()
        return

    chosen = choose_folders(all_folders, args.folders)
    if not chosen:
        sys.exit("No folder to export. Run with --list first.")

    all_mails = []
    for imap_name, readable in chosen:
        mails = export_folder(imap, imap_name, readable, args.max_per_folder)
        print(f"  {readable:<40} {len(mails):>4} mails")
        all_mails.extend(mails)
    imap.logout()

    final, stats = finalize(all_mails, args.max_per_folder, args.min_per_folder)
    write_mails(args.output, final)
    print_summary(final, stats, args.output)
    print("These are real mails: the file is ignored by git, keep it out of any shared folder.")
    print("Next step: python3 -m app.main prepare --dataset", os.path.dirname(args.output) or ".")
