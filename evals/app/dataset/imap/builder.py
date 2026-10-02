"""Builds mails.csv from the mails that are ALREADY FILED in the folders (or Gmail labels)
of a real mailbox.

These mails are the "expected answers": the evals check whether each method puts a mail
back into the folder where its owner filed it.

Nothing is modified in the mailbox: folders are opened read-only and read with BODY.PEEK.
The password is prompted for on the keyboard (or read from the IMAP_PASSWORD variable).
"""

import email
import email.policy
import email.utils
import getpass
import imaplib
import os
import re
import sys

from app import config
from app.dataset.csv_file import write_mails
from app.dataset.extraction import message_text
from app.dataset.selection import ambiguous_ids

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
        msg = email.message_from_bytes(raw, policy=email.policy.default)
        try:
            sender_name, address = email.utils.parseaddr(str(msg.get("From", "")))
        except Exception:
            sender_name, address = "", ""
        try:
            date = email.utils.parsedate_to_datetime(str(msg.get("Date"))).strftime("%Y-%m-%d %H:%M")
        except Exception:
            date = ""
        mails.append({
            "message_id": str(msg.get("Message-ID", "")).strip() or f"{readable_name}:{uid.decode()}",
            "folder": readable_name,
            "date": date,
            "sender_name": sender_name,
            "sender_address": address.lower(),
            "subject": str(msg.get("Subject", "")).strip(),
            "excerpt": message_text(msg),
        })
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

    ambiguous = ambiguous_ids(all_mails)
    seen, final = set(), []
    for m in all_mails:
        if m["message_id"] in ambiguous or m["message_id"] in seen:
            continue
        seen.add(m["message_id"])
        final.append(m)

    size = {}
    for m in final:
        size[m["folder"]] = size.get(m["folder"], 0) + 1
    small = {d for d, n in size.items() if n < args.min_per_folder}
    final = [m for m in final if m["folder"] not in small]

    write_mails(args.output, final)

    print(f"\n{len(final)} mails written to {args.output} "
          f"({len(size) - len(small)} folders).")
    if ambiguous:
        print(f"  {len(ambiguous)} mails present in several folders were discarded.")
    if small:
        print(f"  Folders too small, skipped: {', '.join(sorted(small))}")
    print("Next step: python3 -m app.main prepare --mails", args.output)
