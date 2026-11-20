"""From a raw mail (RFC 822) to the text the app stores and shows to the models.

This is the ONLY implementation: backend/ (sync) and evals/ (dataset builders) both import it,
so the evals measure exactly the text the app produces. Standard library only, Python 3.8+.

    extract(raw_bytes)      -> headers + excerpt (the fields of the `mails` table / of mails.csv)
    message_text(message)   -> the excerpt alone
    model_text(mail, "fr")  -> what a model or an embeddings API receives for one mail
"""

import email
import email.policy
import email.utils
import html
import re
from datetime import datetime, timezone
from typing import Optional

EXCERPT_LENGTH = 1500  # body characters kept per mail


def _header(msg, name: str) -> str:
    try:
        value = str(msg.get(name) or "")
    except Exception:  # malformed header: keep its raw value
        value = next((str(v) for k, v in msg.raw_items() if k.lower() == name.lower()), "")
    return re.sub(r"\s+", " ", value).strip()


def _date(msg, internal_date: Optional[datetime]) -> Optional[datetime]:
    when = None
    try:
        raw = msg.get("Date")
        if raw:
            when = email.utils.parsedate_to_datetime(str(raw))
    except Exception:
        when = None
    when = when or internal_date
    if when is None:
        return None
    if when.tzinfo is None:  # no timezone: treated as UTC
        return when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc)


def _text_content(part) -> str:
    try:
        return part.get_content()
    except Exception:  # unknown charset or badly encoded content
        payload = part.get_payload(decode=True) or b""
        return payload.decode("utf-8", "replace")


def html_to_text(content: str) -> str:
    content = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", content)
    content = re.sub(r"(?s)<[^>]+>", " ", content)
    return html.unescape(content)


def message_text(msg, max_length: Optional[int] = None) -> str:
    """The excerpt of a parsed message: its text body (HTML converted), attachments ignored,
    quoted replies dropped, whitespace collapsed, cut at `max_length` (default EXCERPT_LENGTH)."""
    body = ""
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
    except Exception:
        part = None
    if part is None:
        # No recognised body: first text part that is not an attachment
        for p in msg.walk():
            if p.get_content_maintype() == "text" and p.get_content_disposition() != "attachment":
                part = p
                break
    if part is not None:
        body = _text_content(part)
        if part.get_content_subtype() == "html":
            body = html_to_text(body)
    # Drop quotes of previous replies and collapse whitespace
    lines = [line for line in body.splitlines() if not line.lstrip().startswith(">")]
    body = re.sub(r"\s+", " ", " ".join(lines)).strip()
    return body[:EXCERPT_LENGTH if max_length is None else max_length]


def extract(content: bytes, internal_date: Optional[datetime] = None) -> dict:
    """Headers and excerpt of a raw mail. `date` is a UTC datetime, or None if unknown."""
    msg = email.message_from_bytes(content, policy=email.policy.default)
    try:
        name, address = email.utils.parseaddr(_header(msg, "From"))
    except Exception:
        name, address = "", ""
    recipients = []
    for field in ("To", "Cc"):
        try:
            recipients += [a.lower() for _, a in email.utils.getaddresses([_header(msg, field)]) if a]
        except Exception:
            pass
    return {
        "message_id": _header(msg, "Message-ID") or None,
        "in_reply_to": _header(msg, "In-Reply-To") or None,
        "references": _header(msg, "References") or None,
        "date": _date(msg, internal_date),
        "sender_name": name,
        "sender_address": address.lower(),
        "recipients": ", ".join(recipients),
        "subject": _header(msg, "Subject"),
        "excerpt": message_text(msg),
    }


def model_text(mail, language: str = "fr") -> str:
    """One mail as a model sees it (classifier, LLM, embeddings): sender, subject, excerpt.
    `mail` is any mapping with sender_name, sender_address, subject and excerpt."""
    # The French labels are part of the experiment, do not translate.
    from_label, subject_label = ("From", "Subject") if language == "en" else ("De", "Objet")
    sender = f"{mail['sender_name']} <{mail['sender_address']}>".strip()
    return f"{from_label} : {sender}\n{subject_label} : {mail['subject']}\n\n{mail['excerpt']}".strip()
