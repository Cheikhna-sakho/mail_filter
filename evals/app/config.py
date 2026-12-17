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

import mailsort
import mailtext

# --- Dataset
MAX_MESSAGE_SIZE = 3_000_000  # beyond that (large attachments), only the header is kept
EXCERPT_LENGTH = mailtext.EXCERPT_LENGTH  # set in shared/mailtext: the same value as in the app
NO_FOLDER = "(no folder)"     # expected answer of a mail that must stay "to sort"
SPLIT_SHARES = (0.6, 0.2, 0.2)  # history / validation / test, from the oldest to the most recent mails
HOLDOUT_ONE_IN = 5            # about one folder in 5 is held out and feeds the "no folder" class (0: none)

# --- Enron corpus: the mails are not versioned, `fetch-enron` rebuilds them and checks these values
ENRON_URL = "https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz"
ENRON_SHA256 = "b3da1b3fe0369ec3140bb4fbce94702c33b7da810ec15d718b3fadf5cd748ca7"
ENRON_MAX_PER_FOLDER = 150
ENRON_MIN_PER_FOLDER = 5
ENRON_DATASETS = {  # mailbox: SHA-256 of its mails.csv
    "lokay-m": "13ea7a00a19a6f86cb41469e342dac47f367937e59f608c4c4a77ad4ee30604d",
    "kitchen-l": "307efecb33dbd83288e484b418ce657c23ee135a190624bf284009dbfc21933b",
}
PUBLIC_DIRS = ("datasets", "example")  # under evals/: public or fictional mails, the only ones sent as they are

# --- Rules
# Consumer webmails: the domain says nothing about the sender, so no domain rule.
WEBMAILS = mailsort.WEBMAILS   # set in shared/mailsort: the same list as in the app

# --- History (nearest neighbors on embeddings)
K_NEIGHBORS = mailsort.K_NEIGHBORS   # set in shared/mailsort: the same value as in the app
EMBED_BATCH_SIZE = 32
CURVE_SIZES = (3, 5, 10, 20, 30)   # history sizes per folder tested by --curve
# Similarity floors tried on the validation split: a neighbor below the floor does not vote.
SIMILARITY_FLOORS = (0.0, 0.70, 0.75, 0.80, 0.85, 0.90)

# Local, multilingual models compared with the API one (DECISIONS.md, decision 7).
LOCAL_EMBED_MODELS = ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                      "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
                      "minishlab/potion-multilingual-128M")
LOCAL_EMBED_BATCH_SIZE = 16

# --- Suggestions
TOP_N = mailsort.TOP_N         # folders proposed for a mail left "to sort" (shared/mailsort)

# --- Thresholds: chosen on the validation split, verified on the test split
TARGET_PRECISION = 0.95       # share of correct mails wanted among the mails filed automatically
MIN_FILED = 20                # a threshold filing fewer validation mails than this proves nothing
THRESHOLDS = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 0.98]
CALIBRATION_BINS = [(0, .5), (.5, .7), (.7, .9), (.9, 1.01)]


class Config:
    """Keys, models and prices, read from the environment."""

    def __init__(self, offline: bool = False, embed_local: str = ""):
        self.offline = offline   # answers come from the cache only: no key needed, no request sent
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
        # --embed-local MODEL: the vectors are computed on this computer, nothing is sent
        self.embed_local = bool(embed_local)
        if embed_local:
            self.embed_model, self.embed_price = embed_local, 0.0

    def available(self, key: str) -> bool:
        """A method can run with its key, or without it when its answers are in the cache."""
        return self.offline or bool(key)


def _dataset_options(p, files):
    p.add_argument("--dataset", metavar="DIR",
                   help="folder of a dataset: every file below is read / written there under its default name")
    for name, default, text in files:
        p.add_argument(f"--{name}", metavar="FILE", help=f"{text} (default: {default})")
    p.set_defaults(_files={name: default for name, default, _ in files})


def _privacy_options(p):
    p.add_argument("--anonymize", action="store_true",
                   help="replace names and addresses by pseudonyms before anything is sent to an API "
                        "(required for a dataset outside datasets/ and example/)")
    p.add_argument("--extra-names", default="",
                   help="with --anonymize: other names to remove from the texts, comma-separated (yours, for example)")
    p.add_argument("--offline", action="store_true",
                   help="send nothing: only use the answers already in the cache (no key needed)")


def resolve_files(args) -> None:
    """Fills args.mails, args.cache… : the given value, else the default name inside --dataset."""
    for name, default in getattr(args, "_files", {}).items():
        if getattr(args, name) is None:
            if args.dataset and name == "cache":
                default += ".gz"  # a versioned cache is kept compressed
            setattr(args, name, os.path.join(args.dataset, default) if args.dataset else default)


def parse_args(argv=None) -> argparse.Namespace:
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
    p.add_argument("--max-per-folder", type=int, default=40, help="mails kept per folder, spread over its whole life (default 40)")
    p.add_argument("--min-per-folder", type=int, default=5,
                   help="smaller folders go to the \"no folder\" class (default 5)")
    p.add_argument("--output", default=os.path.join("private", "mails.csv"),
                   help="default private/mails.csv (private/ is ignored by git)")
    p.add_argument("--list", action="store_true", help="only print the folders, then stop")

    p = commands.add_parser("dataset-enron", help="converts an Enron mailbox (maildir) to a test CSV",
                            description="Converts an Enron mailbox (maildir) to a test CSV.")
    p.add_argument("--maildir", default="maildir", help="maildir/ folder of the corpus (default: ./maildir)")
    p.add_argument("--user", required=True, help="e.g. williams-w3, farmer-d, lokay-m, kitchen-l, beck-s")
    p.add_argument("--max-per-folder", type=int, default=40, help="mails kept per folder, spread over its whole life (default 40)")
    p.add_argument("--min-per-folder", type=int, default=5,
                   help="smaller folders go to the \"no folder\" class (default 5)")
    p.add_argument("--output", help="default datasets/enron-<user>/mails.csv")
    p.add_argument("--manifest", action="store_true",
                   help="also write manifest.csv, the list of the mails used with their SHA-256")

    p = commands.add_parser("fetch-enron", help="rebuilds the mails of the versioned Enron datasets",
                            description="Downloads the public Enron corpus (443 MB), checks it, and rebuilds the "
                                        "mails.csv of the versioned datasets. Fails if a mail is missing or differs.")
    p.add_argument("--maildir", default="maildir", help="where the corpus goes (default ./maildir, ignored by git)")
    p.add_argument("--archive", help="use this copy of the archive instead of downloading it")
    p.add_argument("--url", default=ENRON_URL, help="download from a mirror: the archive is checked all the same")

    p = commands.add_parser("prepare", help="creates folders.csv from the mails",
                            description="Creates folders.csv (list of folders + descriptions) from the mails.")
    _dataset_options(p, [("mails", "mails.csv", "the dataset"),
                         ("folders", "folders.csv", "list of folders + descriptions"),
                         ("cache", "api_cache.json", "answers of the APIs")])
    p.add_argument("--generate-descriptions", action="store_true", help="the LLM writes the descriptions")
    _privacy_options(p)

    p = commands.add_parser("run", help="tests the sorting methods and writes the report",
                            description="Tests the sorting methods on the validation and test splits: "
                                        "rules, Jev, LLM, history, cascades.")
    _dataset_options(p, [("mails", "mails.csv", "the dataset"),
                         ("folders", "folders.csv", "list of folders + descriptions"),
                         ("cache", "api_cache.json", "answers of the APIs"),
                         ("report", "report.md", "the report"),
                         ("detail", "results_detail.csv", "mail-by-mail results")])
    p.add_argument("--limit", type=int, help="only test a sample of N mails per split")
    p.add_argument("--no-llm", action="store_true", help="do not call the LLM for classification")
    p.add_argument("--history-only", action="store_true",
                   help="only the rules and the history: neither Jev nor the LLM is called, so the only "
                        "thing sent is the text of the mails to the embeddings model")
    p.add_argument("--embed-local", metavar="MODEL", default="",
                   help="history: compute the embeddings on this computer with this fastembed model "
                        f"(e.g. {LOCAL_EMBED_MODELS[0]}) instead of the API. The text of the mails is not "
                        "sent anywhere. Needs the optional dependency: see README")
    p.add_argument("--chronological", action="store_true",
                   help="rules and history only see the mails older than the tested mail")
    p.add_argument("--curve", action="store_true",
                   help="history: correctly sorted depending on the number of mails kept per folder (3 to 30)")
    p.add_argument("--target-precision", type=float, default=TARGET_PRECISION,
                   help="share of correct mails wanted among the mails filed automatically: each threshold is "
                        f"chosen on the validation split to reach it (default {TARGET_PRECISION})")
    p.add_argument("--parallel", type=int, default=4, help="simultaneous requests (default 4)")
    _privacy_options(p)

    p = commands.add_parser("show", help="prints a few mails exactly as an API would receive them",
                            description="Prints a few mails exactly as an API would receive them (nothing is sent). "
                                        "Use it to check --anonymize before sending anything.")
    _dataset_options(p, [("mails", "mails.csv", "the dataset")])
    p.add_argument("--count", type=int, default=5, help="number of mails, spread over the dataset (default 5)")
    _privacy_options(p)

    args = parser.parse_args(argv)
    resolve_files(args)
    return args
