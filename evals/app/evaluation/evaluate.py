"""The evaluation itself: choose the mails to test, run every available method on them,
write the report."""

import os
import random
import sys

from app import config
from app.api.cache import Cache
from app.api.client import APIError
from app.config import Config
from app.dataset.csv_file import read_folders, read_mails
from app.methods.history.embeddings import compute_embeddings
from app.methods.history.method import history_classify, history_curve, similarities
from app.methods.jev.method import build_criteria, jev_classify
from app.methods.llm.method import llm_classify
from app.methods.rules.method import apply_rules
from app.report.detail import write_detail
from app.report.report import build_report
from app.report.type import ReportContext

from .runner import run_parallel


def excluded_ids(args) -> set:
    """Mails that were used to write the folder descriptions: testing on them would be cheating."""
    if not os.path.exists(config.SAMPLE_FILE) or args.keep_sample:
        return set()
    with open(config.SAMPLE_FILE, encoding="utf-8") as f:
        return {l.strip() for l in f if l.strip()}


def choose_mails_to_test(args, mails, excluded):
    """Indices (in `mails`) of the mails that are evaluated."""
    to_test = [i for i, m in enumerate(mails) if m["message_id"] not in excluded]
    if args.chronological:
        undated = [i for i in to_test if not mails[i]["date"]]
        to_test = [i for i in to_test if mails[i]["date"]]
        if undated:
            print(f"  Chronological mode: {len(undated)} mails without a date excluded from the test")
    if args.limit and args.limit < len(to_test):
        random.Random(42).shuffle(to_test)
        to_test = sorted(to_test[:args.limit])
    return to_test


def run_methods(args, cfg, cache, mails, to_test, folders, descriptions):
    """Runs every method whose key is available. Returns ({method: predictions}, learning curve)."""
    mails_t = [mails[i] for i in to_test]
    res, curve = {}, None
    if cfg.jev_key:
        for language in ("fr", "en"):
            if language == "en" and not any(v["en"] for v in descriptions.values()):
                print("  (Jev EN criteria skipped: no description_en in folders.csv)")
                continue
            keys, criteria = build_criteria(folders, descriptions, language)
            res[f"jev_{language}"] = run_parallel(lambda m: jev_classify(cfg, cache, m, keys, criteria, language),
                                                  mails_t, args.parallel, f"Jev ({language.upper()} criteria)")
    else:
        print("  (Jev skipped: TYPESAFE_API_KEY missing)")
    if cfg.llm_key and not args.no_llm:
        res["llm"] = run_parallel(lambda m: llm_classify(cfg, cache, m, folders, descriptions),
                                  mails_t, args.parallel, f"LLM ({cfg.llm_model})")
    elif not args.no_llm:
        print("  (LLM skipped: LLM_API_KEY missing)")
    if cfg.llm_key:
        try:
            # The history looks for neighbors among ALL the mails, not only the tested ones.
            embeddings = compute_embeddings(cfg, cache, mails)
            sims = similarities(embeddings, mails, to_test, args.chronological)
            res["history"] = history_classify(embeddings, mails, to_test, sims)
            if args.curve:
                curve = history_curve(mails, to_test, sims)
        except APIError as e:
            print(f"  ! History skipped (embeddings unavailable): {e}")
    else:
        print("  (History skipped: LLM_API_KEY missing)")
    return res, curve


def evaluate(args):
    cfg, cache = Config(), Cache(args.cache)
    mails = read_mails(args.mails)
    descriptions = read_folders(args.folders)
    if descriptions is None:
        sys.exit(f"{args.folders} not found: run the prepare command first.")

    excluded = excluded_ids(args)
    folders = sorted({m["folder"] for m in mails})
    # The rules learn from ALL the mails (it is your history), but only the mails
    # that were not used to write the descriptions are evaluated.
    all_rules = apply_rules(mails, args.chronological)
    to_test = choose_mails_to_test(args, mails, excluded)
    mails_t = [mails[i] for i in to_test]
    rules = [all_rules[i] for i in to_test]
    if not mails_t:
        sys.exit("No mail to test (all excluded?). Re-run the prepare command or add --keep-sample.")

    print(f"{len(mails_t)} mails tested, {len(folders)} folders"
          + (f" ({len(excluded & {m['message_id'] for m in mails})} mails excluded: they were used for the descriptions)" if excluded else ""))

    res, curve = run_methods(args, cfg, cache, mails, to_test, folders, descriptions)
    cache.save()

    if not res:
        sys.exit("No API key provided: nothing to test (see README).")

    report = build_report(ReportContext(args=args, cfg=cfg, mails=mails_t, folders=folders,
                                        rules=rules, res=res, curve=curve))
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(report)
    write_detail(args.detail, mails_t, rules, res)
    print(f"\nReport: {args.report}\nMail-by-mail detail: {args.detail}")
