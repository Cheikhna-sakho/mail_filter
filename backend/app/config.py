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

# --- API
PAGE_SIZE = 50
# Origins allowed to call the API (the frontend). Comma-separated in MAILFILTER_CORS_ORIGINS.
CORS_ORIGINS = [o.strip() for o in os.environ.get(
    "MAILFILTER_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]

# --- Secrets
KEYCHAIN_SERVICE = "mail-filter"
