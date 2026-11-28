"""From a raw mail (RFC 822) to the text the app stores and shows to the models.

This is the ONLY implementation: backend/ (sync) and evals/ (dataset builders) both import it,
so the evals measure exactly the text the app produces. Standard library only, Python 3.8+.

    extract(raw_bytes)      -> headers + excerpt (the fields of the `mails` table / of mails.csv)
    signals(raw_bytes)      -> what the headers say besides the text: List-Unsubscribe, and
                               whether the receiving server authenticated the sender's domain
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


# --- Header signals: what a mail says about itself besides its text.

# The only headers `signals` reads: a connector may fetch these alone for a mail it already has.
SIGNAL_HEADERS = ("From", "List-Unsubscribe", "Authentication-Results")

# Values of `sender_auth`: how the receiving server authenticated the domain of the From address.
AUTH_DMARC = "dmarc"    # dmarc=pass
AUTH_DKIM = "dkim"      # no dmarc=pass, but dkim=pass with a signing domain aligned with the sender's
AUTH_FAIL = "fail"      # an Authentication-Results header, and neither of the two
AUTH_NONE = "none"      # no Authentication-Results header at all
AUTHENTICATED = (AUTH_DMARC, AUTH_DKIM)


def _raw_headers(msg, name: str) -> list:
    """Every header of this name, top first, unfolded, without decoding (never raises)."""
    return [re.sub(r"\s+", " ", str(value)).strip()
            for key, value in msg.raw_items() if key.lower() == name.lower()]


def _same_organisation(domain: str, sender_domain: str) -> bool:
    """Relaxed alignment without a public suffix list: one domain is the other, or one of
    its parents (bank.fr signs for news.bank.fr). Two sibling subdomains do not match."""
    if not domain or not sender_domain or "." not in domain:
        return False
    return (domain == sender_domain or sender_domain.endswith("." + domain)
            or domain.endswith("." + sender_domain))


def sender_authentication(header: str, sender_domain: str) -> tuple:
    """(verdict, authserv-id) of ONE Authentication-Results header (RFC 8601) for a sender domain.

    "dmarc" when the header says dmarc=pass (for this domain, if it names one); "dkim" when
    it says dkim=pass for a signing domain aligned with the sender's; "fail" otherwise.
    spf alone is never enough: it authenticates the envelope, not the From the user reads.
    The authserv-id is "" when the server gives none (some Microsoft headers).

    This only repeats what the header says. Whether the header itself can be trusted (it
    is only worth something when the user's own mail server wrote it) is for the caller
    to decide, with the authserv-id."""
    sender_domain = sender_domain.strip().lower()
    text = header
    while True:                                   # comments, possibly nested
        stripped = re.sub(r"\([^()]*\)", " ", text)
        if stripped == text:
            break
        text = stripped
    parts = [part.strip() for part in text.split(";")]
    server = ""
    if parts and "=" not in parts[0]:
        server = (parts[0].split() or [""])[0].lower()
        parts = parts[1:]
    verdict = AUTH_FAIL
    for part in parts:
        method = re.match(r"(?i)(dkim|dmarc)\s*=\s*([a-z]+)", part)
        if not method or method.group(2).lower() != "pass":
            continue
        props = {key.lower(): value.strip('"').lower() for key, value in
                 re.findall(r"(?i)\b(header\.[a-z]+)\s*=\s*(\"[^\"]*\"|\S+)", part)}
        if method.group(1).lower() == "dmarc":
            named = props.get("header.from")
            if named is None or _same_organisation(named, sender_domain):
                return AUTH_DMARC, server
        else:
            signer = props.get("header.d") or props.get("header.i", "").rsplit("@", 1)[-1]
            if _same_organisation(signer, sender_domain):
                verdict = AUTH_DKIM
    return verdict, server


def _sender(msg) -> tuple:
    try:
        name, address = email.utils.parseaddr(_header(msg, "From"))
    except Exception:
        name, address = "", ""
    return name, address.lower()


def _signals(msg, sender_address: str) -> dict:
    # Only the topmost Authentication-Results header: each server adds its own above the
    # ones already there, so the first one is the last server's, the user's own. Any other
    # one travelled with the mail and may have been written by the sender.
    headers = _raw_headers(msg, "Authentication-Results")
    domain = sender_address.rsplit("@", 1)[-1] if "@" in sender_address else ""
    verdict, server = sender_authentication(headers[0], domain) if headers else (AUTH_NONE, "")
    return {
        "list_unsubscribe": any(_raw_headers(msg, "List-Unsubscribe")),
        "sender_auth": verdict,
        "auth_server": server,
    }


def signals(content: bytes) -> dict:
    """The header signals of a raw mail, or of its SIGNAL_HEADERS alone:
    list_unsubscribe (bool), sender_auth (AUTH_*), auth_server (authserv-id, "" if none)."""
    msg = email.message_from_bytes(content, policy=email.policy.default)
    return _signals(msg, _sender(msg)[1])


def extract(content: bytes, internal_date: Optional[datetime] = None) -> dict:
    """Headers, excerpt and header signals of a raw mail. `date` is a UTC datetime, or None
    if unknown."""
    msg = email.message_from_bytes(content, policy=email.policy.default)
    name, address = _sender(msg)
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
        "sender_address": address,
        "recipients": ", ".join(recipients),
        "subject": _header(msg, "Subject"),
        "excerpt": message_text(msg),
        **_signals(msg, address),
    }


def model_text(mail, language: str = "fr") -> str:
    """One mail as a model sees it (classifier, LLM, embeddings): sender, subject, excerpt.
    `mail` is any mapping with sender_name, sender_address, subject and excerpt."""
    # The French labels are part of the experiment, do not translate.
    from_label, subject_label = ("From", "Subject") if language == "en" else ("De", "Objet")
    sender = f"{mail['sender_name']} <{mail['sender_address']}>".strip()
    return f"{from_label} : {sender}\n{subject_label} : {mail['subject']}\n\n{mail['excerpt']}".strip()
