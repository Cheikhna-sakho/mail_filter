"""Every tunable setting of the app, in one place."""

import os
from pathlib import Path

import mailtext

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("MAILFILTER_DB", BACKEND_DIR / "data" / "app.db"))

# --- Sync
SYNC_INTERVAL_S = 5 * 60           # background task: one sync every 5 minutes
INITIAL_IMPORT_MONTHS = 6          # initial import: the last N months
FETCH_BATCH_SIZE = 50              # mails requested from the IMAP server per request
MAX_MESSAGE_SIZE = 3_000_000       # above this (large attachments), only the header is read
CONNECTION_TIMEOUT_S = 30

# --- Extraction
EXCERPT_LENGTH = mailtext.EXCERPT_LENGTH   # body characters kept per mail: set in shared/mailtext, same value in the evals

# Folders excluded from the import: Sent, Trash, Spam, Drafts (+ Gmail virtual folders).
# IMAP "special-use" flags (RFC 6154), compared in lowercase.
EXCLUDED_FLAGS = {"\\sent", "\\trash", "\\junk", "\\drafts", "\\all", "\\flagged",
                  "\\important", "\\noselect", "\\nonexistent"}
# Common FR / EN names, compared in lowercase against the last path segment.
EXCLUDED_FOLDER_NAMES = {
    "sent", "sent items", "sent mail", "sent messages", "envoyés", "éléments envoyés",
    "messages envoyés", "drafts", "brouillons", "trash", "corbeille", "deleted items",
    "deleted messages", "éléments supprimés", "spam", "junk", "junk e-mail", "courrier indésirable",
    "outbox", "boîte d'envoi", "all mail", "tous les messages", "starred", "suivis", "important",
}

# Folders that are not a filing of the user's: never offered as a label on the welcome screen.
# Compared in lowercase against the whole name.
INBOX_FOLDER_NAMES = {"inbox", "boîte de réception", "boite de reception"}

# --- Sorting engine
# K_NEIGHBORS, TOP_N and the webmail list are set in shared/mailsort: same values in the evals.
HISTORY_MIN_SIMILARITY = 0.0       # a neighbor below this similarity does not vote
EMBED_BATCH_SIZE = 32              # texts sent to the embeddings model per request
# Version of each step, stored with every decision: bump it when the step changes its answers.
THREAD_VERSION = "thread-1"
RULES_VERSION = "rules-1"
HISTORY_VERSION = "history-1"
# Version of labels/service_domains.csv: bump it whenever a line of the file changes.
DOMAINS_VERSION = "domains-1"
# The table is a first draft written from memory: it is not used until the user has read it.
# Set to True once labels/service_domains.csv has been reviewed.
DOMAIN_TABLE_REVIEWED = False
NEWSLETTER_VERSION = "list-unsubscribe-1"

# --- API
PAGE_SIZE = 50
# Origins allowed to call the API (the frontend). Comma-separated in MAILFILTER_CORS_ORIGINS.
CORS_ORIGINS = [o.strip() for o in os.environ.get(
    "MAILFILTER_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]

# --- Secrets
KEYCHAIN_SERVICE = "mail-filter"
