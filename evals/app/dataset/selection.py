"""Which mails are kept in a dataset, whatever their source."""


def ambiguous_ids(mails) -> set:
    """Mails present in several folders (common with Gmail labels): they have no single
    "right answer", so they cannot be used to measure a sorting method."""
    folders_by_id = {}
    for m in mails:
        folders_by_id.setdefault(m["message_id"], set()).add(m["folder"])
    return {message_id for message_id, folders in folders_by_id.items() if len(folders) > 1}
