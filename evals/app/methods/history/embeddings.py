"""Turns each mail into a vector with an embeddings model, in batches, cached per mail."""

import time

from app import config
from app.api.cache import Cache
from app.api.client import APIError, post_json
from app.methods.common import state_text


def compute_embeddings(cfg, cache, mails):
    """One embedding per mail (sender + subject + excerpt). Returns, for each mail,
    {"vector", "tokens", "ms"}."""
    texts = [state_text(m, "fr") for m in mails]
    keys = [Cache.key("embed", cfg.embed_model, t) for t in texts]
    todo = [i for i, k in enumerate(keys) if cache.get(k) is None]

    def send(batch):
        t0 = time.time()
        try:
            raw = post_json(f"{cfg.llm_url}/embeddings", cfg.llm_key,
                            {"model": cfg.embed_model, "input": [texts[i] for i in batch]})
        except APIError as e:
            if "HTTP 400" in str(e) and len(batch) > 1:  # batch too big for the API: split it in two
                send(batch[:len(batch) // 2])
                send(batch[len(batch) // 2:])
                return
            raise
        ms = int((time.time() - t0) * 1000) // len(batch)
        tokens = raw.get("usage", {}).get("prompt_tokens", 0) / len(batch)  # split evenly
        for d in sorted(raw["data"], key=lambda d: d["index"]):
            cache.set(keys[batch[d["index"]]], {"vector": [round(x, 6) for x in d["embedding"]],
                                                "tokens": tokens, "ms": ms})

    for n in range(0, len(todo), config.EMBED_BATCH_SIZE):
        send(todo[n:n + config.EMBED_BATCH_SIZE])
        print(f"\r  Embeddings ({cfg.embed_model}): {min(n + config.EMBED_BATCH_SIZE, len(todo))}/{len(todo)}",
              end="", flush=True)
    if todo:
        print()
    return [cache.get(k) for k in keys]
