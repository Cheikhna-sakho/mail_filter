"""Extracts the useful fields of a raw mail (RFC 822): headers and text excerpt.

Taken from message_text() of the evals (evals/app/dataset/extraction.py), plus:
attachments ignored, unknown charsets tolerated.
"""

import email
import email.policy
import email.utils
import html
import re
from datetime import datetime, timezone
from typing import Optional

from app import config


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


def message_text(msg) -> str:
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
    return body[:config.EXCERPT_LENGTH]


def extract(content: bytes, internal_date: Optional[datetime] = None) -> dict:
    """Returns the fields of the `mails` table (except account, provider id and folder)."""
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
