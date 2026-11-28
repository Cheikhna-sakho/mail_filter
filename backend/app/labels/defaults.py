"""The default labels offered on the welcome screen, and the table of known services.

A default label has a stable key (never shown, never translated) and a French name the
user may change. The table of known services (`service_domains.csv`, next to this file)
maps a sender domain to one of these keys: it is data, versioned with the code
(`config.DOMAINS_VERSION`), and it only ever proposes a label (labels/type.py,
`PROPOSING_SOURCES`).
"""

import csv
from functools import lru_cache
from pathlib import Path
from typing import Dict, Final, Optional, Tuple

from mailsort import WEBMAILS

from app import config

SERVICE_DOMAINS_PATH = Path(__file__).with_name("service_domains.csv")

# key -> French name shown on the welcome screen. All of them are topic labels.
DEFAULT_LABELS: Final[Dict[str, str]] = {
    "invoices": "Factures",
    "bank": "Banque",
    "taxes_admin": "Impôts et administratif",
    "health": "Santé",
    "orders_deliveries": "Commandes et livraisons",
    "travel": "Voyages",
    "subscriptions": "Abonnements",
    "newsletters": "Newsletters",
    "social": "Réseaux sociaux",
}
DEFAULT_LABEL_TYPE: Final = "topic"
NEWSLETTERS_KEY: Final = "newsletters"     # the label a List-Unsubscribe header proposes


def read_service_domains(path: Path = SERVICE_DOMAINS_PATH) -> Dict[str, str]:
    """domain -> default label key, as written in the file. Lines starting with # are
    comments. Raises ValueError on an unknown key, a webmail domain or a domain given twice:
    a mistake in the file must not go unnoticed."""
    table = {}
    with open(path, encoding="utf-8", newline="") as f:
        rows = csv.DictReader(line for line in f if line.strip() and not line.startswith("#"))
        for row in rows:
            domain, key = row["domain"].strip().lower(), row["label_key"].strip()
            if key not in DEFAULT_LABELS:
                raise ValueError(f"service_domains.csv: unknown label key {key!r} for {domain}")
            if domain in WEBMAILS:
                raise ValueError(f"service_domains.csv: {domain} is a consumer webmail, "
                                 "its domain says nothing about the sender")
            if domain in table:
                raise ValueError(f"service_domains.csv: {domain} is listed twice")
            table[domain] = key
    return table


@lru_cache(maxsize=1)
def service_domains() -> Dict[str, str]:
    """The table the app uses: empty until the file has been reviewed
    (`config.DOMAIN_TABLE_REVIEWED`)."""
    return read_service_domains() if config.DOMAIN_TABLE_REVIEWED else {}


def service_match(domain: str, table: Optional[Dict[str, str]] = None) -> Optional[Tuple[str, str]]:
    """(line of the table, key of its default label) for a sender domain: the domain itself,
    otherwise its closest parent in the table (mail.exemple.fr -> exemple.fr). None for an
    unknown domain or a webmail."""
    table = service_domains() if table is None else table
    domain = domain.strip().lower()
    if domain in WEBMAILS:
        return None
    parts = domain.split(".")
    for n in range(len(parts) - 1):                 # never the bare top-level domain
        line = ".".join(parts[n:])
        if line in table:
            return line, table[line]
    return None


def service_label_key(domain: str, table: Optional[Dict[str, str]] = None) -> Optional[str]:
    """Key of the default label of a sender domain (see `service_match`), or None."""
    match = service_match(domain, table)
    return match[1] if match else None
