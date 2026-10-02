"""From a raw message to the text excerpt kept in the dataset."""

import html
import re

from app import config


def html_to_text(content: str) -> str:
    content = re.sub(r"(?is)<(script|style|head).*?</\1>", " ", content)
    content = re.sub(r"(?s)<[^>]+>", " ", content)
    return html.unescape(content)


def message_text(msg) -> str:
    body = ""
    try:
        part = msg.get_body(preferencelist=("plain", "html"))
        if part is not None:
            body = part.get_content()
            if part.get_content_type() == "text/html":
                body = html_to_text(body)
    except Exception:
        for part in msg.walk():
            if part.get_content_maintype() == "text":
                try:
                    body = part.get_content()
                except Exception:
                    payload = part.get_payload(decode=True) or b""
                    body = payload.decode("utf-8", "replace")
                if part.get_content_subtype() == "html":
                    body = html_to_text(body)
                break
    # Strip the quotes of previous replies and collapse whitespace
    lines = [l for l in body.splitlines() if not l.lstrip().startswith(">")]
    body = re.sub(r"\s+", " ", " ".join(lines)).strip()
    return body[:config.EXCERPT_LENGTH]
