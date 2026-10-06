"""What several methods share: the text shown to the models, and the notion of "older mail"."""


def state_text(m, language):
    """The mail as shown to Jev, the LLM and the embeddings model: sender, subject, excerpt."""
    # The French labels are part of the experiment, do not translate.
    from_label, subject_label = ("From", "Subject") if language == "en" else ("De", "Objet")
    sender = f"{m['sender_name']} <{m['sender_address']}>".strip()
    return f"{from_label} : {sender}\n{subject_label} : {m['subject']}\n\n{m['excerpt']}".strip()


def older(mails, j, i):
    """True if mail j was received strictly before mail i (mails without a date excluded)."""
    return bool(mails[j]["date"]) and bool(mails[i]["date"]) and mails[j]["date"] < mails[i]["date"]
