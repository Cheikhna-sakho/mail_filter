"""Vocabulary of the labels: the values stored in `labels` and `mail_labels`."""

from typing import Final, Literal

LabelType = Literal["contact", "topic"]
LABEL_TYPES: Final = ("contact", "topic")

LabelMode = Literal["suggestion", "auto"]      # auto: the engine may validate on its own

# Where a label on a mail comes from.
#   thread            the mail it answers carries the label
#   rule              a contact rule written by the user (sender address or domain)
#   domain_table      the sender's domain is a known service (labels/service_domains.csv)
#   list_unsubscribe  the mail has a List-Unsubscribe header: a newsletter
#   history           the nearest older mails vote
#   user              put by hand · import: taken from an existing folder on the welcome screen
Source = Literal["thread", "rule", "domain_table", "list_unsubscribe", "history", "user", "import"]

# Sources that only ever propose: they validate nothing by themselves, whatever they found.
# Their label is validated by the user, or by the engine once the label is in `auto` mode
# (then `validated_by = auto`, which does not vote). DECISIONS.md, decision 8.
PROPOSING_SOURCES: Final = ("domain_table", "list_unsubscribe", "history")

Status = Literal["proposed", "validated", "rejected"]

# Who validated a label. "auto" is the engine validating a suggestion of a proposing source
# on its own, for a label in `auto` mode;
# "import" is the user's own filing, taken from an existing folder on the welcome screen.
ValidatedBy = Literal["user", "rule", "thread", "import", "auto"]

# The validations that count as examples for the history. An automatic validation is not
# one of them: a mistake of the engine would otherwise vote for itself on the next mails
# (DECISIONS.md, decision 6). "import" is one: these are the user's own filings.
VOTING_VALIDATIONS: Final = ("user", "rule", "thread", "import")
