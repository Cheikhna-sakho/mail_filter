"""The sender domains really present in the imported mails, next to the table of known
services: what to read `service_domains.csv` against.

    cd backend && uv run python -m app.labels.review [--db PATH] [--out data/sender_domains.csv]

The output is computed from real mails: it is written under `backend/data/`, which git
ignores, and nothing but counters is printed. The database is opened read-only.
"""

import argparse
import csv
import sqlite3
from collections import Counter
from pathlib import Path

from mailsort import WEBMAILS
from mailtext import AUTHENTICATED

from app import config

from .defaults import read_service_domains

DEFAULT_OUT = config.BACKEND_DIR / "data" / "sender_domains.csv"
COLUMNS = ["domain", "mails", "auth_known", "auth_ok", "auth_ok_share", "list_unsubscribe",
           "webmail", "table_domain", "table_label", "table_service"]


def table_line(domain: str, table: dict) -> str:
    """The domain of the table that covers this one (itself or its closest parent), or ""."""
    parts = domain.split(".")
    return next((".".join(parts[n:]) for n in range(len(parts) - 1) if ".".join(parts[n:]) in table), "")


def sender_domain_rows(db_path: Path) -> list:
    """One row per sender domain, most mails first. `auth_ok_share` is the share of the mails
    whose authentication is known (read at import or read again by a sync) that passed
    dmarc or dkim; empty when none is known yet."""
    table = read_service_domains()
    services = {}
    with open(Path(__file__).with_name("service_domains.csv"), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(line for line in f if line.strip() and not line.startswith("#")):
            services[row["domain"].strip().lower()] = row["service"].strip()
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        columns = {row[1] for row in db.execute("PRAGMA table_info(mails)")}
        has_signals = {"sender_auth", "list_unsubscribe"} <= columns
        query = ("SELECT sender_address, sender_auth, list_unsubscribe FROM mails" if has_signals
                 else "SELECT sender_address, NULL, NULL FROM mails")
        mails, known, ok, unsubscribe = Counter(), Counter(), Counter(), Counter()
        for address, auth, list_unsubscribe in db.execute(query):
            domain = address.rsplit("@", 1)[-1].strip().lower() if address and "@" in address else "(none)"
            mails[domain] += 1
            if auth is not None:
                known[domain] += 1
                ok[domain] += auth in AUTHENTICATED
            unsubscribe[domain] += bool(list_unsubscribe)
    finally:
        db.close()
    rows = []
    for domain, count in sorted(mails.items(), key=lambda item: (-item[1], item[0])):
        line = "" if domain in WEBMAILS else table_line(domain, table)
        rows.append({
            "domain": domain, "mails": count, "auth_known": known[domain], "auth_ok": ok[domain],
            "auth_ok_share": f"{ok[domain] / known[domain]:.2f}" if known[domain] else "",
            "list_unsubscribe": unsubscribe[domain], "webmail": "yes" if domain in WEBMAILS else "",
            "table_domain": line, "table_label": table.get(line, ""), "table_service": services.get(line, ""),
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", type=Path, default=config.DB_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    rows = sender_domain_rows(args.db)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    table = read_service_domains()
    seen = {row["table_domain"] for row in rows if row["table_domain"]}
    print(f"{sum(r['mails'] for r in rows)} mails, {len(rows)} sender domains -> {args.out}")
    print(f"authentication known for {sum(r['auth_known'] for r in rows)} mails")
    print(f"lines of the table seen in the mails: {len(seen)} of {len(table)}")


if __name__ == "__main__":
    main()
