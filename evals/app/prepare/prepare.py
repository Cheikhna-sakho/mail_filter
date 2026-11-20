"""Preparation: folders.csv, the list of folders with a description in French and in English.

Jev and the LLM need these descriptions to know what each folder is for. They can be written
by hand, or by the LLM from the oldest mails of each folder (history split only)."""

import os
import re
import sys
from collections import Counter, defaultdict

from app import config
from app.api.cache import Cache
from app.api.client import APIError
from app.api.llm import extract_json, llm_call
from app.config import Config
from app.dataset.csv_file import read_folders, write_folders
from app.evaluation.evaluate import load_dataset
from app.evaluation.metrics import pct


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


REVIEW_FILE = "folders_review.md"


def sender_stats(folder, by_folder):
    """Who writes in this folder, in the history split: what tells a contact folder from a topic folder."""
    history = [m for m in by_folder[folder] if m["split"] == "history" and m["sender_address"]]
    if not history:
        return None
    elsewhere = {m["sender_address"] for f, ms in by_folder.items() if f != folder
                 for m in ms if m["split"] == "history"}
    counts = Counter(m["sender_address"] for m in history)
    return {"mails": len(history), "senders": len(counts), "top": counts.most_common(1)[0][1] / len(history),
            "exclusive": sum(1 for m in history if m["sender_address"] not in elsewhere) / len(history)}


def review_sheet(args, rows, by_folder) -> str:
    """folders_review.md: the descriptions and the type of each folder, to be read by a human.
    It is a copy for reading: the evals only read folders.csv."""
    L = ["# Folders to proofread\n",
         f"Copy for reading of `{os.path.basename(args.folders)}`, written by `prepare`. **Edit the CSV, not this file**, "
         "then run `prepare` again (without `--generate-descriptions`) to refresh it.\n",
         "- **Description**: what Jev and the LLM are told about the folder. It must describe the *kind* of mail, "
         "without naming a sender or copying an example. Changing one changes their answers: run the evals again.",
         "- **Type**: `contact` if the folder is decided by *who* writes, `topic` if it is decided by *what* the mail "
         "is about. A sender rule should only file into a contact folder.",
         "- The sender figures come from the history split only. Many mails from senders who write nowhere else "
         "suggests a contact folder; many senders shared with other folders suggests a topic folder.\n"]
    for row in rows:
        d, stats = row["folder"], sender_stats(row["folder"], by_folder)
        L.append(f"## {d}\n")
        L.append(f"- Type: **{row['type']}**")
        L.append(f"- Description (FR): {row['description_fr'] or '_none: the folder has fewer than 2 mails in the history_'}")
        L.append(f"- Description (EN): {row['description_en'] or '_none_'}")
        if stats:
            L.append(f"- History: {stats['mails']} mails from {stats['senders']} senders; the first sender writes "
                     f"{pct(stats['top'])} of them; {pct(stats['exclusive'])} come from senders who write in no other folder")
        else:
            L.append("- History: no mail yet (the folder appears later)")
        examples = sorted((m for m in by_folder[d] if m["split"] == "history"), key=lambda m: m["date"])[:5]
        if examples:
            L.append("- First mails of the history (sender | subject):")
            L += [f"  - {m['sender_name'] or m['sender_address']} | {m['subject']}" for m in examples]
        L.append("")
    return "\n".join(L)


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
        desc = existing.get(d, {"fr": "", "en": "", "type": "topic"})
        folder_type = desc.get("type", "topic")  # declared by hand: never overwritten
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
        rows.append({"folder": d, "type": folder_type, "mail_count": len(by_folder[d]),
                     "description_fr": desc["fr"], "description_en": desc["en"]})
    cache.save()

    write_folders(args.folders, rows)
    review = os.path.join(os.path.dirname(os.path.abspath(args.folders)), REVIEW_FILE)
    with open(review, "w", encoding="utf-8") as f:
        f.write(review_sheet(args, rows, by_folder))
    print(f"\n{len(rows)} folders written to {args.folders}.")
    if not args.generate_descriptions:
        print("Fill in the description_fr / description_en columns (one sentence each),\n"
              "or re-run with --generate-descriptions so that the LLM writes them.")
    print(f"To proofread: {review} (then edit {args.folders}, the only file the evals read)")
    print("Next step: python3 -m app.main run", f"--dataset {args.dataset}" if args.dataset else f"--mails {args.mails}",
          "--chronological")
