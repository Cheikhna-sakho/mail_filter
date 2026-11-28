"""Vocabulary of the labels: the values stored in `labels` and `mail_labels`."""

from typing import Final, List, Literal, Optional

from pydantic import BaseModel, Field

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


# ---------------------------------------------------------------- inputs / outputs of the routes

class MailLabelOut(BaseModel):
    """A label on a mail, proposed or validated, and where it comes from."""
    label_id: int
    label: str
    label_type: str
    status: str
    source: str
    # What the source found, to show next to its name: the line of the table of services
    # for `domain_table` ("ameli.fr"). None for the others.
    detail: Optional[str] = None
    # Only the history has a confidence scale; the other sources apply or not (None).
    confidence: Optional[float] = None


class LabelOut(BaseModel):
    id: int
    type: str
    name: str
    mode: str
    default_key: Optional[str]
    validated_mails: int            # mails that carry it, validated
    proposed_mails: int             # mails where it is only a suggestion
    rules: int                      # contact rules that point to it


class NewLabel(BaseModel):
    type: LabelType
    name: str = Field(min_length=1, max_length=80)


class LabelChange(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class DefaultLabelOut(BaseModel):
    key: str
    name: str                       # the default French name
    label_id: Optional[int]         # the label created from it, if any
    label_name: Optional[str]       # its current name (the user may have renamed it)


class ContactRuleOut(BaseModel):
    id: int
    label_id: int
    label: str
    kind: str
    value: str


class NewContactRule(BaseModel):
    label_id: int
    kind: Literal["address", "domain"]
    value: str = Field(min_length=3, max_length=255)


class RuleOffer(BaseModel):
    """A rule the user may want next: "Toujours ranger les mails de … ici ?"."""
    label_id: int
    kind: str
    value: str


class ContactRuleCreated(ContactRuleOut):
    filed_mails: int                        # mails already imported that the new rule just filed
    next_offer: Optional[RuleOffer] = None  # after an address: its domain, unless it is a webmail


class FolderOut(BaseModel):
    account_id: int
    account: str
    folder: str
    mail_count: int
    label_id: Optional[int]         # already imported as this label


class FolderImport(BaseModel):
    account_id: int
    folder: str
    type: LabelType
    name: str = Field(min_length=1, max_length=80)


class DefaultChoice(BaseModel):
    key: str
    name: Optional[str] = Field(default=None, max_length=80)     # None: the default name


class Onboarding(BaseModel):
    folders: List[FolderImport] = []
    defaults: List[DefaultChoice] = []


class OnboardingResult(BaseModel):
    labels_created: int
    mails_imported: int             # mails that got the label of their folder
    filed: int                      # then filed by the engine (thread, rule)
    proposed: int                   # …or left with a suggestion
