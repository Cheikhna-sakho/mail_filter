"""The sections of report.md. Each one takes the context and returns its Markdown lines,
or nothing when it does not apply (method not run, option not requested)."""

import statistics
from collections import Counter, defaultdict
from typing import List

from app import config
from app.evaluation.metrics import accuracy, cost_per_1000, pct

from .type import ReportContext


def calibration_rows(r, mails) -> List[str]:
    """Is the method right as often as it claims? Mails grouped by stated confidence."""
    L = ["| Stated confidence | Mail count | Actual success rate |", "|---|---|---|"]
    for lo, hi in [(0, .5), (.5, .7), (.7, .9), (.9, 1.01)]:
        idx = [i for i in range(len(mails)) if lo <= r[i]["confidence"] < hi]
        if idx:
            L.append(f"| {lo:.1f} – {min(hi, 1):.1f} | {len(idx)} | {pct(accuracy(r, mails, idx))} |")
    return L + [""]


def header(ctx: ReportContext) -> List[str]:
    cfg, res = ctx.cfg, ctx.res
    L = ["# Automatic mail sorting test\n"]
    L.append(f"- **{ctx.n} mails tested**, spread over **{len(ctx.folders)} folders**")
    L.append(f"- Jev: `{cfg.jev_model}` · LLM: `{cfg.llm_model}` ({cfg.llm_url})"
             + (f" · History: `{cfg.embed_model}`, {config.K_NEIGHBORS} nearest neighbors" if "history" in res else ""))
    if ctx.args.chronological:
        L.append("- **Chronological mode**: the rules and the history only see the mails received before the tested mail")
    chance = 1 / len(ctx.folders)
    L.append(f"- At random, {pct(chance)} of the mails would be correctly sorted.\n")
    return L


def overview(ctx: ReportContext) -> List[str]:
    """1. One row per method: coverage, accuracy, cost, time."""
    cfg, mails, rules, res, names, n = ctx.cfg, ctx.mails, ctx.rules, ctx.res, ctx.names, ctx.n
    L = ["## 1. Overview\n"]
    L.append("| Method | Mails handled | Correctly sorted (among those handled) | Cost per 1,000 mails | Median time / mail |")
    L.append("|---|---|---|---|---|")
    covered = [i for i, r in enumerate(rules) if r["pred"]]
    p_rules = accuracy(rules, mails, covered)
    L.append(f"| Sender rules (no AI) | {pct(len(covered) / n)} | {pct(p_rules) if p_rules is not None else '—'} | $0 | ~0 ms |")
    for k, r in res.items():
        price = ((cfg.jev_price, 0) if k.startswith("jev") else (cfg.embed_price, 0) if k == "history"
                 else (cfg.llm_price_in, cfg.llm_price_out))
        ms = statistics.median(x["ms"] for x in r)
        L.append(f"| {names[k]} | 100% | **{pct(accuracy(r, mails))}** | ${cost_per_1000(r, *price):.4f} | {ms:.0f} ms |")
    L.append("")
    no_rule = [i for i in range(n) if not rules[i]["pred"]]
    if no_rule:
        L.append(f"**On the {len(no_rule)} mails that no rule covers** (the real work of the AI): "
                 + ", ".join(f"{names[k]} {pct(accuracy(r, mails, no_rule))}" for k, r in res.items()) + ".\n")
    if cfg.llm_price_default and "llm" in res:
        L.append("> LLM cost computed with a default price ($0.10 / $0.30 per million tokens): "
                 "set `LLM_INPUT_PRICE` and `LLM_OUTPUT_PRICE` to the real price of your model.\n")

    if "jev_fr" in res and "jev_en" in res:
        a, b = accuracy(res["jev_fr"], mails), accuracy(res["jev_en"], mails)
        L.append(f"**FR vs EN criteria:** {pct(a)} versus {pct(b)} → "
                 + ("English criteria help." if b > a + 0.02 else
                    "French criteria are enough." if a >= b - 0.02 else "small gap.") + "\n")
    return L


def jev_threshold(ctx: ReportContext) -> List[str]:
    """2. Filing only above a confidence threshold: how much is filed, how accurately."""
    best = ctx.best_jev
    if not best:
        return []
    mails, n, r = ctx.mails, ctx.n, ctx.res[best]
    L = [f"## 2. Jev with a confidence threshold ({ctx.names[best].lower()})\n"]
    L.append("Below the threshold, the mail **stays in the inbox** instead of being filed. "
             "This is the key trade-off of the product: filing a lot, without mistakes.\n")
    L.append("| Threshold | Mails filed automatically | Correctly sorted among those filed | Left in the inbox |")
    L.append("|---|---|---|---|")
    for s in config.THRESHOLDS:
        idx = [i for i in range(n) if r[i]["confidence"] >= s]
        p = accuracy(r, mails, idx)
        L.append(f"| {s:.2f} | {pct(len(idx) / n)} | {pct(p) if p is not None else '—'} | {pct(1 - len(idx) / n)} |")
    L.append("")
    L.append("**Calibration** (if Jev is well calibrated, \"confidence\" ≈ \"success rate\"):\n")
    L += calibration_rows(r, mails)
    return L


def cascade_with_llm(ctx: ReportContext) -> List[str]:
    """3. Cheapest first: rules, then Jev, and the LLM only when Jev is not confident enough."""
    best = ctx.best_jev
    if not best or "llm" not in ctx.res:
        return []
    cfg, mails, rules, n = ctx.cfg, ctx.mails, ctx.rules, ctx.n
    rj, rl = ctx.res[best], ctx.res["llm"]
    L = ["## 3. Cascade: rules → Jev → LLM only if Jev hesitates\n"]
    L.append("| Jev threshold | Correctly sorted overall | Sent to the LLM | Cost per 1,000 mails |")
    L.append("|---|---|---|---|")
    for s in config.THRESHOLDS[1:]:
        correct, llm_count, cost = 0, 0, 0.0
        for i in range(n):
            if rules[i]["pred"]:
                pred = rules[i]["pred"]
            else:
                cost += rj[i]["tokens_in"] * cfg.jev_price / 1e6
                if rj[i]["confidence"] >= s:
                    pred = rj[i]["pred"]
                else:
                    llm_count += 1
                    pred = rl[i]["pred"]
                    cost += (rl[i]["tokens_in"] * cfg.llm_price_in + rl[i]["tokens_out"] * cfg.llm_price_out) / 1e6
            correct += pred == mails[i]["folder"]
        L.append(f"| {s:.2f} | {pct(correct / n)} | {pct(llm_count / n)} | ${1000 * cost / n:.4f} |")
    p_llm = accuracy(rl, mails)
    L.append(f"\nReference, LLM alone: {pct(p_llm)} for ${cost_per_1000(rl, cfg.llm_price_in, cfg.llm_price_out):.4f} / 1,000 mails.\n")
    return L


def cascade_without_llm(ctx: ReportContext) -> List[str]:
    """3 bis. The cascade of the app: rules, then history, then Jev, otherwise "to sort"."""
    if "history" not in ctx.res:
        return []
    args, mails, rules, n = ctx.args, ctx.mails, ctx.rules, ctx.n
    best = ctx.best_jev
    rh = ctx.res["history"]
    rj = ctx.res[best] if best else None
    stages = "rules → history → Jev" if rj else "rules → history"
    L = [f"## 3 bis. Cascade without LLM: {stages} → otherwise \"to sort\"\n"]
    L.append("The threshold in the column applies to the history"
             + (f"; Jev only files if its confidence is ≥ {args.jev_threshold:.2f} (`--jev-threshold`)" if rj else "")
             + ". Otherwise, the mail stays in the inbox (\"to sort\").\n")
    L.append("| Threshold | Filed automatically | Correctly sorted among those filed | of which rules | of which history"
             + (" | of which Jev" if rj else "") + " | To sort |")
    L.append("|---|---|---|---|---" + ("|---" if rj else "") + "|---|")
    for s in config.THRESHOLDS[1:]:
        filed, correct, by_stage = 0, 0, Counter()
        for i in range(n):
            if rules[i]["pred"]:
                pred, stage = rules[i]["pred"], "rules"
            elif rh[i]["confidence"] >= s and rh[i]["pred"]:
                pred, stage = rh[i]["pred"], "history"
            elif rj and rj[i]["confidence"] >= args.jev_threshold and rj[i]["pred"]:
                pred, stage = rj[i]["pred"], "jev"
            else:
                continue
            filed += 1
            by_stage[stage] += 1
            correct += pred == mails[i]["folder"]
        L.append(f"| {s:.2f} | {pct(filed / n)} | {pct(correct / filed) if filed else '—'} | "
                 f"{pct(by_stage['rules'] / n)} | {pct(by_stage['history'] / n)} | "
                 + (f"{pct(by_stage['jev'] / n)} | " if rj else "") + f"{pct(1 - filed / n)} |")
    L.append("")
    L.append("**History calibration** (confidence = share of the vote of the winning folder among the "
             f"{config.K_NEIGHBORS} nearest neighbors):\n")
    L += calibration_rows(rh, mails)
    return L


def history_learning_curve(ctx: ReportContext) -> List[str]:
    """3 ter. How many filed mails per folder does the history need? (--curve)"""
    if not ctx.curve:
        return []
    L = ["## 3 ter. History: how many filed mails are needed per folder?\n"]
    L.append("Each folder only keeps its N most recent mails"
             + (" older than the tested mail" if ctx.args.chronological else "") + ".\n")
    L.append(f"| N mails per folder | Correctly sorted | Filed automatically (confidence ≥ {config.CURVE_THRESHOLD}) "
             "| Correctly sorted among them |")
    L.append("|---|---|---|---|")
    for n_max, p, share, p_confident in ctx.curve:
        L.append(f"| {n_max or 'all'} | {pct(p)} | {pct(share)} | {pct(p_confident) if p_confident is not None else '—'} |")
    L.append("")
    return L


def per_folder(ctx: ReportContext) -> List[str]:
    """4. A global score can hide one folder that goes wrong."""
    mails, res, names = ctx.mails, ctx.res, ctx.names
    L = ["## 4. Success per folder\n"]
    headers = ["Folder", "Count"] + [names[k] for k in res]
    L.append("| " + " | ".join(headers) + " |")
    L.append("|" + "---|" * len(headers))
    per = defaultdict(list)
    for i, m in enumerate(mails):
        per[m["folder"]].append(i)
    for d in sorted(per, key=lambda d: -len(per[d])):
        cells = [d, str(len(per[d]))] + [pct(accuracy(res[k], mails, per[d])) for k in res]
        L.append("| " + " | ".join(cells) + " |")
    L.append("")
    return L


def confusions(ctx: ReportContext) -> List[str]:
    """5. Which folders does Jev mix up?"""
    best = ctx.best_jev
    if not best:
        return []
    mails, r = ctx.mails, ctx.res[best]
    conf = Counter((mails[i]["folder"], r[i]["pred"] or "(none)")
                   for i in range(ctx.n) if r[i]["pred"] != mails[i]["folder"])
    if not conf:
        return []
    L = [f"## 5. Most frequent confusions ({ctx.names[best].lower()})\n"]
    L.append("| True folder | Wrongly filed in | Count |")
    L.append("|---|---|---|")
    for (v, p), c in conf.most_common(10):
        L.append(f"| {v} | {p} | {c} |")
    L.append("\nTip: two folders that are often confused may need a more precise description "
             "in `folders.csv`, or should be merged.\n")
    return L


def reading_guide(ctx: ReportContext) -> List[str]:
    L = ["## 6. How to read these results\n"]
    L.append("- **What matters for the product** is the row of table 2 where \"correctly sorted among those filed\" "
             "exceeds ~95%: that is the share of mails you can file without the user losing trust.")
    L.append("- If the cascade (table 3) reaches the accuracy of the LLM alone for a fraction of its cost, "
             "the rules → Jev → LLM architecture is validated.")
    L.append("- The expected answers are **your own filing**: if it was itself inconsistent "
             "(the same type of mail in two folders), no method can reach 100%.")
    L.append("- Jev is mostly trained in English: if \"EN criteria\" clearly beats \"FR criteria\", "
             "keep the folder descriptions in English in the app.")
    return L
