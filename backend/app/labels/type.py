"""Vocabulary of the labels: the values stored in `labels` and `mail_labels`."""

from typing import Final, Literal

LabelType = Literal["contact", "topic"]
LABEL_TYPES: Final = ("contact", "topic")

LabelMode = Literal["suggestion", "auto"]      # auto: the engine may validate on its own

# Where a suggestion comes from.
Source = Literal["thread", "rule", "history", "user", "import"]

Status = Literal["proposed", "validated", "rejected"]

# Who validated a label. "auto" is the engine validating a history suggestion on its own;
# "import" is the user's own filing, taken from an existing folder on the welcome screen.
ValidatedBy = Literal["user", "rule", "thread", "import", "auto"]

# The validations that count as examples for the history. An automatic validation is not
# one of them: a mistake of the engine would otherwise vote for itself on the next mails
# (DECISIONS.md, decision 6).
VOTING_VALIDATIONS: Final = ("user", "rule", "thread", "import")
