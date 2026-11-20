"""Preparation: folders.csv, the list of folders with a description in French and in English.

Jev and the LLM need these descriptions to know what each folder is for. They can be written
by hand, or by the LLM from the oldest mails of each folder (history split only)."""

import re
import sys
from collections import defaultdict

from app import config
from app.api.cache import Cache
from app.api.client import APIError
from app.api.llm import extract_json, llm_call
from app.config import Config
from app.dataset.csv_file import read_folders, write_folders
from app.evaluation.evaluate import load_dataset


def describe_folder(cfg, cache, folder, examples_mails):
    """Asks the LLM for a one-sentence description of the folder, in French and in English."""
    examples = "\n".join(f"- {m['sender_name'] or m['sender_address']} | {m['subject']}" for m in examples_mails)
    # French prompt sent to the LLM (part of the experiment, do not translate).
    prompt = (f"Voici des e-mails rangés dans le dossier « {folder} » (expéditeur | objet) :\n{examples}\n\n"
              "Écris une description courte (une phrase, 25 mots max) du TYPE de mails qui doivent aller "
              "dans ce dossier, en français puis en anglais. Ne répète pas le nom du dossier. Ne cite aucun "
              "expéditeur, aucune entreprise, aucune personne ni aucun sujet précis tiré des exemples. "
              "Texte brut, sans Markdown. Réponds uniquement en JSON : "
              '{"description_fr": "...", "description_en": "..."}')
    text, *_ = llm_call(cfg, cache, [{"role": "user", "content": prompt}], max_tokens=200)
    resp = extract_json(text)
    # Cleanup: strip Markdown bold and any « » quotation marks
    return {lg: re.sub(r"\s+", " ", re.sub(r"\*\*|[«»]", "", str(resp.get(f"description_{lg}", "")))).strip()
            for lg in ("fr", "en")}


def prepare(args):
    cfg, cache = Config(offline=args.offline), Cache(args.cache)
    mails = load_dataset(args)
    by_folder = defaultdict(list)
    for m in mails:
        if m["folder"] != config.NO_FOLDER:
            by_folder[m["folder"]].append(m)
    existing = read_folders(args.folders) or {}
    rows = []

    if args.generate_descriptions and not cfg.available(cfg.llm_key):
        sys.exit("--generate-descriptions needs LLM_API_KEY.")

    for d in sorted(by_folder):
        desc = existing.get(d, {"fr": "", "en": ""})
        if args.generate_descriptions:
            # Each folder is described from its OLDEST mails, taken in the history split only
            # (up to 10): the validation and test mails never help to write a description.
            oldest = sorted((m for m in by_folder[d] if m["split"] == "history"), key=lambda m: m["date"])[:10]
            if len(oldest) < 2:
                print(f"  {d} → (fewer than 2 mails in the history: no description, the name only)")
                desc = {"fr": "", "en": ""}
            else:
                try:
                    desc = describe_folder(cfg, cache, d, oldest)
                except APIError as e:
                    sys.exit(f"  ! {d}: {e}")
                print(f"  {d} → {desc['fr']}")
        rows.append({"folder": d, "mail_count": len(by_folder[d]),
                     "description_fr": desc["fr"], "description_en": desc["en"]})
    cache.save()

    write_folders(args.folders, rows)
    print(f"\n{len(rows)} folders written to {args.folders}.")
    if not args.generate_descriptions:
        print("Fill in the description_fr / description_en columns (one sentence each),\n"
              "or re-run with --generate-descriptions so that the LLM writes them.")
    print("Next step: python3 -m app.main run", f"--dataset {args.dataset}" if args.dataset else f"--mails {args.mails}",
          "--chronological")
