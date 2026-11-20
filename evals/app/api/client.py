"""HTTP calls to the model APIs (Jev, LLM, embeddings), with retries."""

import json
import time
import urllib.error
import urllib.request


class APIError(Exception):
    pass


class Gate:
    """Decides whether a request may be sent at all (see app/privacy.py). Closed: every
    method can still read the cache, and a missing answer is an APIError."""
    open = True
    reason = ""


def post_json(url, key, body, attempts=5):
    """POSTs a JSON body and returns the JSON answer. Retries with a doubling wait
    on rate limits, server errors and network failures."""
    if not Gate.open:
        raise APIError(f"Not sent ({Gate.reason})")
    data = json.dumps(body).encode("utf-8")
    wait = 2.0
    for attempt in range(attempts):
        req = urllib.request.Request(url, data=data, method="POST", headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            if e.code in (429, 500, 502, 503, 504) and attempt < attempts - 1:
                time.sleep(wait)
                wait *= 2
                continue
            raise APIError(f"HTTP {e.code} on {url}: {detail}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < attempts - 1:
                time.sleep(wait)
                wait *= 2
                continue
            raise APIError(f"Network: {e}")
