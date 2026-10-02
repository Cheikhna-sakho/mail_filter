"""Every setting of the evals in one place: tunable constants, environment, command line.

Environment variables:
  TYPESAFE_API_KEY   Jev key (required to test Jev)
  TYPESAFE_BASE_URL  default https://api.typesafe.ai
  JEV_MODEL          default jev-1.13.0 (pinned version: thresholds stay valid)
  LLM_API_KEY        LLM key (optional, but needed for the LLM, the history and the cascade)
  LLM_BASE_URL       default https://api.mistral.ai/v1 (any OpenAI-compatible API)
  LLM_MODEL          default mistral-small-latest
  LLM_INPUT_PRICE / LLM_OUTPUT_PRICE   $ per million tokens (default 0.10 / 0.30, adjust as needed)
  JEV_PRICE          $ per million input tokens (default 0.042)
  EMBED_MODEL        embeddings model for the "history" method (default mistral-embed)
  EMBED_PRICE        $ per million embedding tokens (default 0.10)
  IMAP_PASSWORD      mailbox password for dataset-imap (otherwise prompted on the keyboard)
"""

import argparse
import os

# --- Dataset
MAX_MESSAGE_SIZE = 3_000_000  # beyond that (large attachments), only the header is kept
EXCERPT_LENGTH = 1500         # body characters kept per mail

# --- Rules
# Consumer webmails: the domain says nothing about the sender, so no domain rule.
WEBMAILS = {"gmail.com", "googlemail.com", "yahoo.fr", "yahoo.com", "hotmail.fr", "hotmail.com",
            "outlook.fr", "outlook.com", "live.fr", "live.com", "orange.fr", "wanadoo.fr", "free.fr",
            "sfr.fr", "neuf.fr", "laposte.net", "icloud.com", "me.com", "gmx.fr", "gmx.com",
            "protonmail.com", "proton.me", "aol.com", "bbox.fr", "numericable.fr"}

# --- History (nearest neighbors on embeddings)
K_NEIGHBORS = 5
EMBED_BATCH_SIZE = 32
CURVE_SIZES = (3, 5, 10, 20, 30)   # history sizes per folder tested by --curve
CURVE_THRESHOLD = 0.9

# --- Report
THRESHOLDS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]

# --- Files
SAMPLE_FILE = "description_sample.txt"   # mails used to write the descriptions, excluded from the test


class Config:
    """Keys, models and prices, read from the environment."""

    def __init__(self):
        self.jev_key = os.environ.get("TYPESAFE_API_KEY", "")
        self.jev_url = os.environ.get("TYPESAFE_BASE_URL", "https://api.typesafe.ai").rstrip("/")
        self.jev_model = os.environ.get("JEV_MODEL", "jev-1.13.0")
        self.jev_price = float(os.environ.get("JEV_PRICE", "0.042"))
        self.llm_key = os.environ.get("LLM_API_KEY", "")
        self.llm_url = os.environ.get("LLM_BASE_URL", "https://api.mistral.ai/v1").rstrip("/")
        self.llm_model = os.environ.get("LLM_MODEL", "mistral-small-latest")
        self.llm_price_in = float(os.environ.get("LLM_INPUT_PRICE", "0.10"))
        self.llm_price_out = float(os.environ.get("LLM_OUTPUT_PRICE", "0.30"))
        self.llm_price_default = "LLM_INPUT_PRICE" not in os.environ
        self.llm_json_mode = True
        self.embed_model = os.environ.get("EMBED_MODEL", "mistral-embed")
        self.embed_price = float(os.environ.get("EMBED_PRICE", "0.10"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python3 -m app.main",
        description="Evals of the mail sorting methods: rules, Jev, LLM, history, cascades.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = commands.add_parser("dataset-imap", help="exports already-filed mails (IMAP) to a test CSV",
                            description="Exports already-filed mails (IMAP) to a test CSV.")
    p.add_argument("--server", required=True, help="e.g. imap.gmail.com, imap.orange.fr, imap.free.fr, ssl0.ovh.net")
    p.add_argument("--port", type=int, default=993)
    p.add_argument("--user", required=True, help="your mail address")
    p.add_argument("--folders", help="comma-separated list of folders (otherwise: all except system folders)")
    p.add_argument("--max-per-folder", type=int, default=40, help="most recent mails kept per folder (default 40)")
    p.add_argument("--min-per-folder", type=int, default=5, help="skip smaller folders (default 5)")
    p.add_argument("--output", default="mails.csv")
    p.add_argument("--list", action="store_true", help="only print the folders, then stop")

    p = commands.add_parser("dataset-enron", help="converts an Enron mailbox (maildir) to a test CSV",
                            description="Converts an Enron mailbox (maildir) to a test CSV.")
    p.add_argument("--maildir", default="maildir", help="maildir/ folder of the corpus (default: ./maildir)")
    p.add_argument("--user", required=True, help="e.g. williams-w3, farmer-d, lokay-m, kitchen-l, beck-s")
    p.add_argument("--max-per-folder", type=int, default=40, help="most recent mails kept per folder (default 40)")
    p.add_argument("--min-per-folder", type=int, default=5, help="skip smaller folders (default 5)")
    p.add_argument("--output", default="mails.csv")

    p = commands.add_parser("prepare", help="creates folders.csv from the mails",
                            description="Creates folders.csv (list of folders + descriptions) from the mails.")
    p.add_argument("--mails", default="mails.csv")
    p.add_argument("--folders", default="folders.csv", help="list of folders + descriptions")
    p.add_argument("--generate-descriptions", action="store_true", help="the LLM writes the descriptions")
    p.add_argument("--cache", default="api_cache.json")

    p = commands.add_parser("run", help="tests the sorting methods and writes the report",
                            description="Tests the sorting of French mails: rules, Jev, LLM, history, cascades.")
    p.add_argument("--mails", default="mails.csv")
    p.add_argument("--folders", default="folders.csv", help="list of folders + descriptions")
    p.add_argument("--limit", type=int, help="only test a sample of N mails")
    p.add_argument("--no-llm", action="store_true", help="do not call the LLM for classification")
    p.add_argument("--keep-sample", action="store_true",
                   help="also evaluate the mails used to write the descriptions (optimistic result)")
    p.add_argument("--chronological", action="store_true",
                   help="rules and history only see the mails older than the tested mail")
    p.add_argument("--curve", action="store_true",
                   help="history: correctly sorted depending on the number of mails kept per folder (3 to 30)")
    p.add_argument("--jev-threshold", type=float, default=0.95,
                   help="cascade without LLM: minimum Jev confidence to file (default 0.95)")
    p.add_argument("--parallel", type=int, default=4, help="simultaneous requests (default 4)")
    p.add_argument("--report", default="report.md")
    p.add_argument("--detail", default="results_detail.csv")
    p.add_argument("--cache", default="api_cache.json")

    return parser.parse_args()
