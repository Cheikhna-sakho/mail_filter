"""The exact mails of a dataset, without their text: manifest.csv has one line per mail, with
its identifier, its path in the corpus, its split and the SHA-256 of the raw file.

It is what the repository versions instead of the mails: a rebuilt dataset is accepted only
if every line matches."""

import csv
import hashlib
import os
from typing import List

FIELDS = ["message_id", "path", "split", "sha256"]
SHOWN = 5  # problems printed per kind, the rest is counted


def file_sha256(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def manifest_rows(mails, maildir) -> List[dict]:
    """`mails` come from the Enron builder: each has the `path` of its file under `maildir`."""
    return [{"message_id": m["message_id"], "path": m["path"], "split": m["split"],
             "sha256": file_sha256(os.path.join(maildir, m["path"]))} for m in mails]


def write_manifest(path, rows) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_manifest(path) -> List[dict]:
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def differences(expected, rebuilt) -> List[str]:
    """Empty when the rebuilt dataset holds exactly the expected mails."""
    want, got = ({r["path"]: r for r in rows} for rows in (expected, rebuilt))
    kinds = {
        "missing": [p for p in want if p not in got],
        "unexpected": [p for p in got if p not in want],
        "different content": [p for p in want if p in got and want[p]["sha256"] != got[p]["sha256"]],
        "different identifier or split": [
            p for p in want if p in got and any(want[p][c] != got[p][c] for c in ("message_id", "split"))],
    }
    problems = []
    for kind, paths in kinds.items():
        problems += [f"{kind}: {p}" for p in paths[:SHOWN]]
        if len(paths) > SHOWN:
            problems.append(f"{kind}: {len(paths) - SHOWN} more")
    return problems
