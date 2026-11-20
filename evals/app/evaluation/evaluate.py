"""The evaluation itself: run every available method on the validation and test splits,
choose the thresholds on the first, verify them on the second, write the report."""

import random
import sys

from app import config, privacy
from app.api.cache import Cache
from app.api.client import APIError, Gate
from app.config import Config
from app.dataset.csv_file import read_folders, read_mails
from app.methods.common import state_text
from app.methods.history.embeddings import compute_embeddings
from app.methods.history.method import history_classify, history_curve, similarities
from app.methods.jev.method import build_criteria, jev_classify
from app.methods.llm.method import llm_classify
from app.methods.rules.method import apply_rules
from app.report.detail import write_detail
from app.report.report import build_report
from app.report.type import ReportContext, Split

from .runner import run_parallel
from .thresholds import choose_history, choose_threshold


def load_dataset(args):
    """The mails of the dataset, pseudonymized if asked. Also closes the gate of the API
    calls when this dataset may not be sent (see app/privacy.py)."""
    mails = read_mails(args.mails)
    if args.anonymize:
        mails = privacy.pseudonymize(mails, [n for n in args.extra_names.split(",") if n.strip()])
        print("  Names and addresses replaced by pseudonyms before any request")
    if not privacy.sending_allowed(args):
        Gate.open, Gate.reason = False, privacy.explain_refusal(args)
        print(f"  ! {Gate.reason}")
    return mails


def show(args):
    """Prints a few mails exactly as an API would receive them. Sends nothing."""
    args.offline = True
    mails = load_dataset(args)
    step = max(1, len(mails) // max(1, args.count))
    for m in mails[::step][:args.count]:
        print("-" * 72)
        print(state_text(m, "fr"))
    print("-" * 72)
    print(f"{min(args.count, len(mails))} mails out of {len(mails)}"
          + ("" if args.anonymize else " — WITHOUT --anonymize: this is the real text"))


def choose_mails_to_test(args, mails):
    """Indices (in `mails`) of the validation and test mails, in the order of the file."""
    to_test = []
    for split in ("validation", "test"):
        idx = [i for i, m in enumerate(mails) if m["split"] == split and (m["date"] or not args.chronological)]
        if args.limit and args.limit < len(idx):
            random.Random(42).shuffle(idx)
            idx = idx[:args.limit]
        to_test += idx
    return sorted(to_test)


def run_methods(args, cfg, cache, mails, to_test, folders, descriptions):
    """Runs every method that can run. Returns ({method: predictions}, history predictions
    for each similarity floor, similarities of the history)."""
    mails_t = [mails[i] for i in to_test]
    res, by_floor, sims = {}, {}, None
    if args.history_only:
        print("  (Jev and LLM not run: --history-only)")
    elif cfg.available(cfg.jev_key):
        for language in ("fr", "en"):
            if not any(v[language] for v in descriptions.values()):
                print(f"  (Jev {language.upper()} criteria skipped: no description_{language} in folders.csv)")
                continue
            keys, criteria = build_criteria(folders, descriptions, language)
            r = run_parallel(lambda m: jev_classify(cfg, cache, m, keys, criteria, language),
                             mails_t, args.parallel, f"Jev ({language.upper()} criteria)")
            if r:
                res[f"jev_{language}"] = r
    else:
        print("  (Jev skipped: TYPESAFE_API_KEY missing)")
    if args.history_only:
        pass
    elif cfg.available(cfg.llm_key) and not args.no_llm:
        r = run_parallel(lambda m: llm_classify(cfg, cache, m, folders, descriptions),
                         mails_t, args.parallel, f"LLM ({cfg.llm_model})")
        if r:
            res["llm"] = r
    elif not args.no_llm:
        print("  (LLM skipped: LLM_API_KEY missing)")
    if cfg.embed_local or cfg.available(cfg.llm_key):
        try:
            # The history looks for neighbors among ALL the mails, not only the tested ones.
            embeddings = compute_embeddings(cfg, cache, mails)
            sims = similarities(embeddings, mails, to_test, args.chronological)
            by_floor = {floor: history_classify(embeddings, mails, to_test, sims, floor)
                        for floor in config.SIMILARITY_FLOORS}
        except APIError as e:
            print(f"  ! History skipped (embeddings unavailable): {e}")
    else:
        print("  (History skipped: LLM_API_KEY missing)")
    return res, by_floor, sims


def evaluate(args):
    cfg, cache = Config(offline=args.offline, embed_local=args.embed_local), Cache(args.cache)
    mails = load_dataset(args)
    descriptions = read_folders(args.folders)
    if descriptions is None:
        sys.exit(f"{args.folders} not found: run the prepare command first.")

    folders = sorted({m["folder"] for m in mails if m["folder"] != config.NO_FOLDER})
    # The rules learn from all the filed mails (it is your history); only the validation
    # and test mails are evaluated.
    all_rules = apply_rules(mails, args.chronological)
    to_test = choose_mails_to_test(args, mails)
    if not to_test:
        sys.exit("No mail to test: the validation and test splits are empty.")
    counts = {s: {"filed": sum(1 for m in mails if m["split"] == s and m["folder"] != config.NO_FOLDER),
                  "none": sum(1 for m in mails if m["split"] == s and m["folder"] == config.NO_FOLDER)}
              for s in ("history", "validation", "test")}
    print(f"{len(to_test)} mails tested (validation + test), {len(folders)} folders, "
          f"{counts['history']['filed']} older mails as history")

    res, by_floor, sims = run_methods(args, cfg, cache, mails, to_test, folders, descriptions)
    cache.save()
    if not res and not by_floor:
        sys.exit("No method could run: no API key, or nothing may be sent for this dataset (see README).")

    def split(name, history_floor):
        pos = [p for p, i in enumerate(to_test) if mails[i]["split"] == name]
        r = {k: [v[p] for p in pos] for k, v in res.items()}
        if by_floor:
            r["history"] = [by_floor[history_floor][p] for p in pos]
        return Split(mails=[mails[to_test[p]] for p in pos], rules=[all_rules[to_test[p]] for p in pos], res=r), pos

    # Every choice is made on the validation split…
    validation, val_pos = split("validation", 0.0)
    choices = {k: choose_threshold(r, validation.mails, args.target_precision) for k, r in validation.res.items()}
    floor = 0.0
    if by_floor:
        choices["history"] = choose_history({f: [r[p] for p in val_pos] for f, r in by_floor.items()},
                                            validation.mails, args.target_precision)
        floor = choices["history"].min_similarity
        validation, _ = split("validation", floor)
    # … and only applied to the test split.
    test, test_pos = split("test", floor)

    curve = None
    if args.curve and sims:
        curve = history_curve(mails, [to_test[p] for p in test_pos], [sims[p] for p in test_pos], floor)

    ctx = ReportContext(args=args, cfg=cfg, folders=folders, counts=counts, validation=validation, test=test,
                        choices=choices, curve=curve, anonymized=args.anonymize,
                        history_no_floor=[by_floor[0.0][p] for p in test_pos] if floor else None,
                        folder_types={f: descriptions.get(f, {}).get("type", "topic") for f in folders})
    with open(args.report, "w", encoding="utf-8") as f:
        f.write(build_report(ctx))
    write_detail(args.detail, [("validation", validation), ("test", test)])
    print(f"\nReport: {args.report}\nMail-by-mail detail: {args.detail}")
