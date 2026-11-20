"""Method 2: Jev (TypeSafe), a classifier that picks one of the described folders."""

import re
import time
import unicodedata

from app import config
from app.api.cache import Cache
from app.api.client import post_json
from app.methods.common import state_text
from app.methods.type import Prediction


def slug(text, taken):
    # The "dossier" fallback ends up in the criteria keys sent to Jev: kept as is.
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-zA-Z0-9]+", "_", t).strip("_").lower()[:50] or "dossier"
    base, n = t, 2
    while t in taken:
        t = f"{base}_{n}"
        n += 1
    taken.add(t)
    return t


def build_criteria(folders, descriptions, language):
    """Returns (key → folder, key → criterion text): what Jev chooses from."""
    taken, keys, criteria = set(), {}, {}
    for d in folders:
        k = slug(d, taken)
        keys[k] = d
        desc = (descriptions.get(d, {}) or {}).get(language, "")
        criteria[k] = f"{d} : {desc}" if desc else d
    return keys, criteria


def top_folders(choice, probas, keys, n=config.TOP_N):
    """The n most probable folders according to Jev, its own choice first (the probabilities
    are rounded, so the choice is not always the strict maximum)."""
    order = sorted((k for k in probas if k in keys), key=lambda k: (k != choice, -probas[k], k))
    if choice in keys and choice not in order:
        order.insert(0, choice)
    return [keys[k] for k in order[:n]]


def jev_classify(cfg, cache, m, keys, criteria, language) -> Prediction:
    # Payload sent to Jev: the French instruction and the "dossier" question name
    # are part of the experiment, do not translate.
    instructions = ("Which folder should this email be filed in?" if language == "en"
                    else "Dans quel dossier ce mail doit-il être rangé ?")
    body = {"model": cfg.jev_model, "state": state_text(m, language),
            "questions": {"dossier": {"type": "choice", "instructions": instructions,
                                      "criteria": criteria}}}
    k = Cache.key("jev", body)
    resp = cache.get(k)
    if resp is None:
        t0 = time.time()
        raw = post_json(f"{cfg.jev_url}/v1/systemone", cfg.jev_key, body)
        resp = {"raw": raw, "ms": int((time.time() - t0) * 1000)}
        cache.set(k, resp)
    answer = resp["raw"].get("answers", {}).get("dossier", {})
    probas = answer.get("probabilities") or {}
    choice = answer.get("choice")
    confidence = answer.get("confidence")
    if confidence is None:
        confidence = max(probas.values()) if probas else 0.0
    return {"pred": keys.get(choice), "confidence": float(confidence), "top": top_folders(choice, probas, keys),
            "tokens_in": resp["raw"].get("usage", {}).get("input_tokens", 0),
            "tokens_out": 0, "ms": resp["ms"]}
