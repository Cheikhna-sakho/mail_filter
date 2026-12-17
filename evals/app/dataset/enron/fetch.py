"""Rebuilds the mails of the versioned Enron datasets from the public corpus.

The repository does not hold the mails, only the list of those used (manifest.csv). This
command downloads the corpus, checks its SHA-256, extracts the mailboxes it needs, builds
mails.csv again and compares every mail with the list. Any difference stops it."""

import os
import shutil
import sys
import tarfile
import urllib.request

from app import config
from app.dataset.csv_file import write_mails
from app.dataset.enron.builder import select_mails
from app.dataset.enron.manifest import differences, file_sha256, manifest_rows, read_manifest

BLOCK = 1 << 20


def download(url, path) -> None:
    print(f"Downloading {url} (≈ 443 MB)…")
    partial = path + ".part"
    with urllib.request.urlopen(url, timeout=60) as response, open(partial, "wb") as f:
        shutil.copyfileobj(response, f, BLOCK)
    os.replace(partial, path)


def check_archive(path, expected) -> None:
    found = file_sha256(path)
    if found != expected:
        sys.exit(f"{path} is not the expected archive.\n  expected SHA-256: {expected}\n"
                 f"  found:            {found}\nDelete it and run the command again.")


def extract_mailboxes(archive, maildir, users) -> None:
    """Writes only the files of `users`. Each mailbox gets its final name once it is complete,
    so an interrupted extraction is never taken for a whole mailbox."""
    for user in users:
        shutil.rmtree(os.path.join(maildir, user + ".part"), ignore_errors=True)
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            parts = member.name.split("/")
            if not member.isfile() or len(parts) < 3 or parts[1] not in users or ".." in parts:
                continue
            target = os.path.join(maildir, parts[1] + ".part", *parts[2:])
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with tar.extractfile(member) as source, open(target, "wb") as f:
                shutil.copyfileobj(source, f, BLOCK)
    for user in users:
        partial = os.path.join(maildir, user + ".part")
        if not os.path.isdir(partial):
            sys.exit(f"Mailbox {user} not found in {archive}.")
        os.replace(partial, os.path.join(maildir, user))


def rebuild(user, dataset, maildir) -> None:
    mails, _ = select_mails(maildir, user, config.ENRON_MAX_PER_FOLDER, config.ENRON_MIN_PER_FOLDER)
    problems = differences(read_manifest(os.path.join(dataset, "manifest.csv")), manifest_rows(mails, maildir))
    if problems:
        sys.exit(f"{user}: the rebuilt dataset is not the one of the report.\n  " + "\n  ".join(problems)
                 + f"\nDelete {os.path.join(maildir, user)} and run the command again.")
    output = os.path.join(dataset, "mails.csv")
    write_mails(output + ".part", mails)
    if file_sha256(output + ".part") != config.ENRON_DATASETS[user]:
        os.remove(output + ".part")
        sys.exit(f"{user}: the mails are the right ones, but the text extracted from them differs from the one "
                 "of the report (shared/mailtext or the Python version changed).")
    os.replace(output + ".part", output)
    print(f"{user}: {len(mails)} mails, all identical to the list -> {output}")


def fetch_enron(args) -> None:
    os.makedirs(args.maildir, exist_ok=True)
    users = list(config.ENRON_DATASETS)
    absent = [u for u in users if not os.path.isdir(os.path.join(args.maildir, u))]
    if absent:
        archive = args.archive or os.path.join(args.maildir, os.path.basename(config.ENRON_URL))
        if not os.path.exists(archive):
            if args.archive:
                sys.exit(f"File not found: {archive}")
            download(args.url, archive)
        check_archive(archive, config.ENRON_SHA256)
        print("Archive checked. Extracting:", ", ".join(absent))
        extract_mailboxes(archive, args.maildir, absent)
    for user in users:
        rebuild(user, os.path.join("datasets", f"enron-{user}"), args.maildir)
