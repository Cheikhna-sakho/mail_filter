"""Method 3: a general-purpose LLM (OpenAI-compatible API, e.g. Mistral), asked through a prompt."""

import re
import unicodedata

from app import config
from app.api.llm import extract_json, llm_call
from app.methods.common import state_text
from app.methods.type import Prediction


def normalize(text):
    """Folder name without accents, case or punctuation: the LLM rarely copies it exactly."""
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def folder_list(folders, descriptions) -> str:
    return "\n".join(f"- {d}" + (f" : {descriptions.get(d, {}).get('fr')}" if descriptions.get(d, {}).get("fr") else "")
                     for d in folders)


def llm_suggest(cfg, cache, m, folders, descriptions, n=config.TOP_N):
    """A second question to the LLM: its n most likely folders, most likely first. Kept apart
    from llm_classify so that the single-answer results stay what they were. Returns
    (folders, input tokens, output tokens)."""
    # French prompt sent to the LLM (part of the experiment, do not translate).
    system = (f"Tu ranges des e-mails dans des dossiers. Propose les {n} dossiers les plus probables pour "
              "l'e-mail, du plus probable au moins probable. Réponds uniquement avec un objet JSON "
              '{"dossiers": ["<nom exact d\'un dossier de la liste>", ...]}.')
    user = f"Dossiers disponibles :\n{folder_list(folders, descriptions)}\n\nE-mail :\n{state_text(m, 'fr')}"
    text, t_in, t_out, _ = llm_call(cfg, cache, [{"role": "system", "content": system},
                                                 {"role": "user", "content": user}])
    names = extract_json(text).get("dossiers", [])
    by_norm = {normalize(d): d for d in folders}
    top = []
    for name in names if isinstance(names, list) else []:
        folder = by_norm.get(normalize(str(name)))
        if folder and folder not in top:
            top.append(folder)
    return top[:n], t_in, t_out


def llm_classify(cfg, cache, m, folders, descriptions) -> Prediction:
    # French prompt sent to the LLM (part of the experiment, do not translate). The JSON
    # keys "dossier" / "confiance" of its answer are dictated by this prompt.
    folders_text = folder_list(folders, descriptions)
    system = ("Tu ranges des e-mails dans des dossiers. Réponds uniquement avec un objet JSON "
              '{"dossier": "<nom exact d\'un dossier de la liste>", "confiance": <nombre entre 0 et 1>}.')
    user = f"Dossiers disponibles :\n{folders_text}\n\nE-mail :\n{state_text(m, 'fr')}"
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
    # The cost and the time stay those of the single-answer question.
    top, _, _ = llm_suggest(cfg, cache, m, folders, descriptions)
    return {"pred": pred, "confidence": confidence, "top": top,
            "tokens_in": t_in, "tokens_out": t_out, "ms": ms}
