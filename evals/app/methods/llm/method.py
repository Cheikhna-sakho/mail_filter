"""Method 3: a general-purpose LLM (OpenAI-compatible API, e.g. Mistral), asked through a prompt."""

import re
import unicodedata

from app.api.llm import extract_json, llm_call
from app.methods.common import state_text
from app.methods.type import Prediction


def normalize(text):
    """Folder name without accents, case or punctuation: the LLM rarely copies it exactly."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def llm_classify(cfg, cache, m, folders, descriptions) -> Prediction:
    # French prompt sent to the LLM (part of the experiment, do not translate). The JSON
    # keys "dossier" / "confiance" of its answer are dictated by this prompt.
    folder_list = "\n".join(f"- {d}" + (f" : {descriptions.get(d, {}).get('fr')}" if descriptions.get(d, {}).get("fr") else "")
                            for d in folders)
    system = ("Tu ranges des e-mails dans des dossiers. Réponds uniquement avec un objet JSON "
              '{"dossier": "<nom exact d\'un dossier de la liste>", "confiance": <nombre entre 0 et 1>}.')
    user = f"Dossiers disponibles :\n{folder_list}\n\nE-mail :\n{state_text(m, 'fr')}"
    text, t_in, t_out, ms = llm_call(cfg, cache, [{"role": "system", "content": system},
                                                  {"role": "user", "content": user}])
    resp = extract_json(text)
    by_norm = {normalize(d): d for d in folders}
    if "dossier" not in resp:
        # The model sometimes answers {"<folder>": <confidence>, ...} instead of the requested
        # format: we keep the known folder with the highest numeric value.
        candidates = [(v, k) for k, v in resp.items()
                      if normalize(k) in by_norm and isinstance(v, (int, float)) and not isinstance(v, bool)]
        if candidates:
            max_conf, max_name = max(candidates)
            resp = {"dossier": max_name, "confiance": max_conf}
    name = str(resp.get("dossier", ""))
    pred = name if name in folders else None
    if pred is None:
        pred = by_norm.get(normalize(name))
    try:
        confidence = float(resp.get("confiance", 0))
    except (TypeError, ValueError):
        confidence = 0.0
    return {"pred": pred, "confidence": confidence, "tokens_in": t_in, "tokens_out": t_out, "ms": ms}
