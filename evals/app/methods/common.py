"""What several methods share: the text shown to the models, and the notion of "older mail"."""

from mailtext import model_text

from app import config

# The mail as shown to Jev, the LLM and the embeddings model: sender, subject, excerpt.
# Same function as the app (shared/mailtext).
state_text = model_text


def older(mails, j, i):
    """True if mail j was received strictly before mail i (mails without a date excluded)."""
    return bool(mails[j]["date"]) and bool(mails[i]["date"]) and mails[j]["date"] < mails[i]["date"]


def is_example(m) -> bool:
    """A mail the user has filed: it can serve as an example. A "no folder" mail cannot:
    in real life it sits unfiled in the inbox."""
    return m["folder"] != config.NO_FOLDER
