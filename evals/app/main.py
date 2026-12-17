#!/usr/bin/env python3
"""Entry point of the evals: python3 -m app.main <command> [options]

  dataset-imap    build mails.csv from the folders of a real mailbox (read-only)
  dataset-enron   build mails.csv from a mailbox of the Enron corpus
  fetch-enron     rebuild the mails of the versioned Enron datasets, and check them
  prepare         list the folders of mails.csv and describe them (folders.csv)
  run             compare the sorting methods and write the report
  show            print a few mails as an API would receive them (to check --anonymize)

Run `python3 -m app.main <command> --help` for the options of a command.
No dependency to install: only the Python 3.8+ standard library.
"""

from typing import Callable, Dict, Final

from app.config import parse_args
from app.dataset.enron.builder import build_from_enron
from app.dataset.enron.fetch import fetch_enron
from app.dataset.imap.builder import build_from_imap
from app.evaluation.evaluate import evaluate, show
from app.prepare.prepare import prepare

COMMAND_HANDLERS: Final[Dict[str, Callable]] = {
    "dataset-imap": build_from_imap,
    "dataset-enron": build_from_enron,
    "fetch-enron": fetch_enron,
    "prepare": prepare,
    "run": evaluate,
    "show": show,
}


def main():
    args = parse_args()
    COMMAND_HANDLERS[args.command](args)


if __name__ == "__main__":
    main()
