"""The sections of report.md. Each one takes the context and returns its Markdown lines,
or nothing when it does not apply (method not run, option not requested).

Every rate is written "93.2% [89.1–95.9] (191/205)": the rate, its 95% confidence interval
(Wilson), the counts. Thresholds are chosen on the validation split; unless a table says
otherwise, the figures are those of the test split.
"""

from collections import Counter, defaultdict  # noqa: F401
from typing import List

from app import config
from app.evaluation.metrics import (cost_per_1000, files, hits, is_correct, median_ms, pct, rate,
                                    selective, suggestions, top_hits, with_folder)

from app.evaluation.cascade import VARIANTS, Settings, choose_cascade, run_cascade

from .type import ReportContext


def fmt_threshold(t) -> str:
    return "none reaches the target" if t is None else f"{t:.2f}"


def header(ctx: ReportContext) -> List[str]:
    cfg, res, c = ctx.cfg, ctx.test.res, ctx.counts
    L = ["# Automatic mail sorting test\n"]
    L.append(f"- Dataset: `{ctx.args.mails}`, **{len(ctx.folders)} folders** + the \"{config.NO_FOLDER}\" class "
             "(mails that must stay \"to sort\")")
    L.append("- Temporal split, oldest mails first: "
             + ", ".join(f"**{s}** {c[s]['filed']} filed + {c[s]['none']} \"{config.NO_FOLDER}\""
                         for s in ("history", "validation", "test")))
    L.append(f"- Tested here: {ctx.validation.n} validation mails (thresholds are chosen there) "
             f"and {ctx.test.n} test mails (they are verified there)")
    models = ([f"Jev: `{cfg.jev_model}`"] if any(k.startswith("jev") for k in res) else []) \
        + ([f"LLM: `{cfg.llm_model}` ({cfg.llm_url})"] if "llm" in res else []) \
        + ([f"History: `{cfg.embed_model}`" + (" (computed on this computer, nothing sent)" if cfg.embed_local else "")
            + f", {config.K_NEIGHBORS} nearest neighbors"] if "history" in res else [])
    L.append("- " + " · ".join(models))
    if ctx.args.history_only:
        L.append("- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called")
    if ctx.args.chronological:
        L.append("- **Chronological mode**: the rules and the history only see the mails received before the tested mail")
    else:
        L.append("- **Leave-one-out mode**: the rules and the history also see mails received AFTER the tested "
                 "mail. Optimistic; use `--chronological` for a result that holds in real life")
    if ctx.anonymized:
        L.append("- Names and addresses were replaced by pseudonyms before any request (`--anonymize`)")
    L.append(f"- At random, {pct(1 / len(ctx.folders))} of the filed mails would be correctly sorted.")
    L.append("- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far "
             "the true rate may be from the one measured on so few mails.\n")
    return L


def overview(ctx: ReportContext) -> List[str]:
    """1. One row per method, every answer taken (no threshold), on the test mails that have a folder."""
    cfg, t, names = ctx.cfg, ctx.test, ctx.names
    filed = with_folder(t.mails)
    L = ["## 1. Overview: every answer taken, no threshold (test split)\n"]
    L.append(f"On the {len(filed)} test mails that have a folder. The \"{config.NO_FOLDER}\" mails come in section 2: "
             "without a threshold, a method that always answers gets them all wrong.\n")
    L.append("| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |")
    L.append("|---|---|---|---|---|")
    covered = [i for i in filed if t.rules[i]["pred"]]
    L.append(f"| Sender rules (no AI) | {rate(len(covered), len(filed))} | {rate(*hits(t.rules, t.mails, covered))} | $0 | ~0 ms |")
    for k, r in t.res.items():
        price = ((cfg.jev_price, 0) if k.startswith("jev") else (cfg.embed_price, 0) if k == "history"
                 else (cfg.llm_price_in, cfg.llm_price_out))
        answered = [i for i in filed if r[i]["pred"] is not None]
        L.append(f"| {names[k]} | {rate(len(answered), len(filed))} | **{rate(*hits(r, t.mails, answered))}** | "
                 f"${cost_per_1000(r, *price):.4f} | {median_ms(r):.0f} ms |")
    L.append("")
    no_rule = [i for i in filed if not t.rules[i]["pred"]]
    if no_rule and t.res:
        L.append(f"**On the {len(no_rule)} mails that no rule covers** (the real work of a model), correctly sorted "
                 "among all of them:\n")
        for k, r in t.res.items():
            L.append(f"- {names[k]}: {rate(*hits(r, t.mails, no_rule))}")
        L.append("")
    failed = {k: sum(1 for x in r if x.get("error")) for k, r in t.res.items()}
    if any(failed.values()):
        L.append("> Failed requests, counted as \"no answer\": "
                 + ", ".join(f"{names[k]} {n}" for k, n in failed.items() if n) + ".\n")
    if cfg.llm_price_default and "llm" in t.res:
        L.append("> LLM cost computed with a default price ($0.10 / $0.30 per million tokens): "
                 "set `LLM_INPUT_PRICE` and `LLM_OUTPUT_PRICE` to the real price of your model.\n")
    return L


def suggestions_top_n(ctx: ReportContext) -> List[str]:
    """1b. When the mail stays "to sort", is the right folder among the few proposed?"""
    t, names, n = ctx.test, ctx.names, config.TOP_N
    if not t.res:
        return []
    filed = with_folder(t.mails)
    L = [f"## 1b. Suggestions: is the right folder among the first {n} proposed? (test split)\n"]
    L.append(f"On the same {len(filed)} test mails that have a folder, **all of them in the denominator**: a mail "
             "for which a method proposes nothing counts as a miss. This is what the \"to sort\" screen needs: "
             "the user picks among the folders proposed instead of searching the whole list. "
             f"A \"{config.NO_FOLDER}\" mail has no right suggestion and is left out.\n")
    L.append(f"| Method | First suggestion is right | Right folder among the first {n} | Folders proposed per mail (average) |")
    L.append("|---|---|---|---|")
    rows = [("Sender rules (no AI): one folder at most", t.rules)]
    for k, r in t.res.items():
        rows.append((names[k], r))
        if k == "history" and ctx.history_no_floor:
            rows.append(("History, every neighbor votes (no similarity floor)", ctx.history_no_floor))
    for label, r in rows:
        average = sum(len(suggestions(r[i])[:n]) for i in filed) / len(filed) if filed else 0.0
        L.append(f"| {label} | {rate(*top_hits(r, t.mails, 1, filed))} | **{rate(*top_hits(r, t.mails, n, filed))}** "
                 f"| {average:.1f} |")
    L.append("")
    L.append(f"- History proposes the folders of its {config.K_NEIGHBORS} nearest neighbors, heaviest vote first: "
             "when they all sit in one folder, it proposes that one only.")
    if "history" in t.res and ctx.choices["history"].min_similarity:
        L.append(f"- The first History row keeps the similarity floor chosen for filing "
                 f"({ctx.choices['history'].min_similarity:.2f}); the second lets every neighbor vote.")
    if any(k.startswith("jev") for k in t.res):
        L.append(f"- Jev: its {n} most probable folders, its own choice first.")
    if "llm" in t.res:
        L.append(f"- LLM: a second question asking for its {n} most likely folders in order. Its first suggestion "
                 "can therefore differ from its single answer of the table above, and this second question is "
                 "not in the cost column.")
    L.append("")
    return L


def thresholds(ctx: ReportContext) -> List[str]:
    """2. The key table: threshold chosen on validation, verified on test."""
    methods = ctx.main_methods
    if not methods:
        return []
    t, names, target = ctx.test, ctx.names, ctx.args.target_precision
    L = ["## 2. Filing automatically: threshold chosen on validation, verified on test\n"]
    L.append("A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "
             f"\"to sort\". For each method, the threshold kept is the lowest one that gives at least **{pct(target)} "
             f"of correct mails among those filed** on the validation split (and files at least {config.MIN_FILED} "
             "of them). It is then applied, once, to the test split: that row is the result.\n")
    L.append("| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** "
             f"| **Test: correct among filed** | Test: \"{config.NO_FOLDER}\" mails filed anyway |")
    L.append("|---|---|---|---|---|---|---|")
    verdicts = []
    for k in methods:
        choice = ctx.choices[k]
        label = fmt_threshold(choice.threshold)
        if k == "history" and choice.threshold is not None:
            label += f" (similarity floor {choice.min_similarity:.2f})"
        if choice.threshold is None:
            L.append(f"| {names[k]} | {label} | — | — | — | — | — |")
            verdicts.append(f"- {names[k]}: no threshold reaches {pct(target)} on the validation split. "
                            "It cannot file on its own; at best it suggests.")
            continue
        sv, st = choice.validation, selective(t.res[k], t.mails, choice.threshold)
        L.append(f"| {names[k]} | {label} | {rate(sv.filed, sv.n)} | {rate(sv.correct, sv.filed)} | "
                 f"**{rate(st.filed, st.n)}** | **{rate(st.correct, st.filed)}** | {rate(st.none_filed, st.none)} |")
        if not st.filed:
            verdicts.append(f"- {names[k]}: files nothing on the test split at this threshold.")
        elif st.precision >= target:
            verdicts.append(f"- {names[k]}: the target holds on the test split ({pct(st.precision)} ≥ {pct(target)}).")
        else:
            verdicts.append(f"- {names[k]}: the target does **not** hold on the test split "
                            f"({pct(st.precision)} < {pct(target)}): the threshold chosen on validation was optimistic.")
    L.append("")
    L += verdicts + [""]
    L.append("Read the interval before the rate: with a few dozen filed mails, \"100%\" may well be 90% in real life.\n")

    for k in methods:
        choice = ctx.choices[k]
        L.append(f"**{names[k]}, validation split, every threshold tried**"
                 + (f" (similarity floor {choice.min_similarity:.2f})" if k == "history" else "") + ":\n")
        L.append("| Threshold | Filed | Correct among filed | |")
        L.append("|---|---|---|---|")
        for threshold, s in choice.grid:
            L.append(f"| {threshold:.2f} | {rate(s.filed, s.n)} | {rate(s.correct, s.filed)} | "
                     f"{'← kept' if threshold == choice.threshold else ''} |")
        L.append("")
    return L


def calibration(ctx: ReportContext) -> List[str]:
    """3. Is a method right as often as it claims?"""
    methods = ctx.main_methods
    if not methods:
        return []
    t = ctx.test
    L = ["## 3. Calibration: is a method right as often as it claims? (test split)\n"]
    L.append("Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group "
             "falls inside its confidence range. Overconfident: it falls below.\n")
    for k in methods:
        r = t.res[k]
        L.append(f"**{ctx.names[k]}**\n")
        L.append("| Stated confidence | Actual success rate |")
        L.append("|---|---|")
        for lo, hi in config.CALIBRATION_BINS:
            idx = [i for i in range(t.n) if r[i]["pred"] is not None and lo <= r[i]["confidence"] < hi]
            if idx:
                L.append(f"| {lo:.1f} – {min(hi, 1):.1f} | {rate(*hits(r, t.mails, idx))} |")
        L.append("")
    return L


RULE_USES = {"always": "A rule files as soon as it applies",
             "agree": "A rule files only if the history proposes the same folder",
             "contact": "A rule files only into a contact folder",
             "never": "No rule: the history alone"}


def fmt_settings(variant: str, s) -> str:
    history = "history never files" if s.history is None else f"history ≥ {s.history:.2f}"
    return history + (f", agreement ≥ {s.agree:.2f}" if variant == "agree" else "")


def cascade_without_llm(ctx: ReportContext) -> List[str]:
    """4. The cascade of the app, and four ways of using the rules in it."""
    if "history" not in ctx.test.res:
        return []
    best, target, types = ctx.best_jev, ctx.args.target_precision, ctx.folder_types
    tail = [("jev", None, ctx.choices[best].threshold)] if best else []
    L = ["## 4. Cascade without LLM: rules → history → otherwise \"to sort\", four ways of using the rules\n"]
    L.append("A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the "
             f"rules. Its settings are those that file the most validation mails with at least {pct(target)} correct "
             "among filed (the strictest ones when several file as many); they are then applied once to the "
             "test split.\n")
    contacts = sorted(f for f, t in types.items() if t == "contact")
    L.append("Contact folders (column `type` of `folders.csv`, declared by hand): "
             + (", ".join(f"`{f}`" for f in contacts) if contacts else "none") + ". Every other folder is a topic folder.\n")
    if best and ctx.choices[best].threshold is not None:
        L.append(f"After the history, Jev files at its threshold of section 2 ({ctx.choices[best].threshold:.2f}).\n")
    L.append("| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** "
             f"| **Test: correct among filed** | Test: filed by a rule, and correct | Test: \"{config.NO_FOLDER}\" mails filed anyway |")
    L.append("|---|---|---|---|---|---|---|---|")
    notes = []
    for variant in VARIANTS:
        def stages(split):
            return [(name, split.res[best], threshold) for name, _, threshold in tail]
        settings, v = choose_cascade(ctx.validation, variant, target, types, stages(ctx.validation))
        label = RULE_USES[variant]
        if settings is None:
            # Nothing reaches the target: shown with the history threshold of section 2, for information
            settings = Settings(ctx.choices["history"].threshold)
            v = run_cascade(ctx.validation, variant, settings, types, stages(ctx.validation))
            label += " ⚠"
            notes.append(f"- ⚠ {RULE_USES[variant]}: no setting reaches {pct(target)} on the validation split. "
                         "The row uses the history threshold of section 2, for information only.")
        t = run_cascade(ctx.test, variant, settings, types, stages(ctx.test))
        L.append(f"| {label} | {fmt_settings(variant, settings)} | {rate(v.filed, v.n)} | {rate(v.correct, v.filed)} | "
                 f"**{rate(t.filed, t.n)}** | **{rate(t.correct, t.filed)}** | "
                 f"{rate(t.correct_by_stage['rules'], t.by_stage['rules'])} | {rate(t.none_filed, t.none)} |")
    L.append("")
    L += notes + ([""] if notes else [])

    # Where the rules go wrong when they always file
    t = ctx.test
    fired = [i for i in range(t.n) if t.rules[i]["pred"]]
    wrong = [i for i in fired if not is_correct(t.rules[i], t.mails[i])]
    if fired:
        no_folder = sum(1 for i in wrong if t.mails[i]["folder"] == config.NO_FOLDER)
        L.append(f"Where the rules go wrong on the test split: {len(wrong)} errors out of {len(fired)} rules applied, "
                 f"of which {no_folder} on a \"{config.NO_FOLDER}\" mail (known sender, kind of mail never filed) "
                 f"and {len(wrong) - no_folder} between two known folders.\n")
        L.append("| Folder chosen by the rule | Type | Rules applied | Correct |")
        L.append("|---|---|---|---|")
        per = defaultdict(list)
        for i in fired:
            per[t.rules[i]["pred"]].append(i)
        for f in sorted(per, key=lambda f: (-len(per[f]), f)):
            L.append(f"| {f} | {types.get(f, 'topic')} | {len(per[f])} | {rate(*hits(t.rules, t.mails, per[f]))} |")
        L.append("")
    return L


def cascade_with_llm(ctx: ReportContext) -> List[str]:
    """5. Cheapest first: rules, then Jev, and the LLM for everything Jev is not sure about."""
    best = ctx.best_jev
    if not best or "llm" not in ctx.test.res:
        return []
    cfg, t = ctx.cfg, ctx.test
    rj, rl, kept = t.res[best], t.res["llm"], ctx.choices[best].threshold
    L = ["## 5. Cascade with LLM: rules → Jev → the LLM answers whenever Jev hesitates (test split)\n"]
    L.append("Here every mail is filed (the LLM always answers), so this measures accuracy against cost, "
             "not safe automatic filing.\n")
    L.append("| Jev threshold | Correctly sorted overall | Sent to the LLM | Cost per 1,000 mails | |")
    L.append("|---|---|---|---|---|")
    for s in config.THRESHOLDS:
        correct, llm_count, cost = 0, 0, 0.0
        for i in range(t.n):
            if t.rules[i]["pred"]:
                answer = t.rules[i]
            else:
                cost += rj[i]["tokens_in"] * cfg.jev_price / 1e6
                if files(rj[i], s):
                    answer = rj[i]
                else:
                    llm_count += 1
                    answer = rl[i]
                    cost += (rl[i]["tokens_in"] * cfg.llm_price_in + rl[i]["tokens_out"] * cfg.llm_price_out) / 1e6
            correct += is_correct(answer, t.mails[i])
        L.append(f"| {s:.2f} | {rate(correct, t.n)} | {pct(llm_count / t.n)} | ${1000 * cost / t.n:.4f} | "
                 f"{'← Jev threshold kept in section 2' if s == kept else ''} |")
    L.append(f"\nReference, LLM alone: {rate(*hits(rl, t.mails))} for "
             f"${cost_per_1000(rl, cfg.llm_price_in, cfg.llm_price_out):.4f} / 1,000 mails.\n")
    return L


def history_learning_curve(ctx: ReportContext) -> List[str]:
    """6. How many filed mails per folder does the history need? (--curve)"""
    if not ctx.curve:
        return []
    t, threshold = ctx.test, ctx.choices["history"].threshold
    L = ["## 6. History: how many filed mails are needed per folder? (test split)\n"]
    L.append("Each folder only keeps its N most recent mails"
             + (" older than the tested mail" if ctx.args.chronological else "") + ".\n")
    L.append("| N mails per folder | Correctly sorted (mails with a folder, no threshold) | "
             + (f"Filed at the threshold kept ({threshold:.2f}) | Correct among filed |" if threshold is not None else ""))
    L.append("|---|---|" + ("---|---|" if threshold is not None else ""))
    filed = with_folder(t.mails)
    for n_max, votes in ctx.curve:
        r = [{"pred": p, "confidence": c} for p, c in votes]
        line = f"| {n_max or 'all'} | {rate(*hits(r, t.mails, filed))} |"
        if threshold is not None:
            s = selective(r, t.mails, threshold)
            line += f" {rate(s.filed, s.n)} | {rate(s.correct, s.filed)} |"
        L.append(line)
    L.append("")
    return L


def per_folder(ctx: ReportContext) -> List[str]:
    """7. A global score can hide one folder that goes wrong."""
    t, names = ctx.test, ctx.names
    if not t.res:
        return []
    L = ["## 7. Success per folder: every answer taken, no threshold (test split)\n"]
    L.append("Share of the mails of each folder that are put back in it, with the 95% interval. "
             "With so few mails per folder, only large gaps mean something.\n")
    headers = ["Folder", "Mails"] + [names[k] for k in t.res]
    L.append("| " + " | ".join(headers) + " |")
    L.append("|" + "---|" * len(headers))
    per = defaultdict(list)
    for i in with_folder(t.mails):
        per[t.mails[i]["folder"]].append(i)
    for d in sorted(per, key=lambda d: (-len(per[d]), d)):
        cells = [d, str(len(per[d]))] + [rate(*hits(t.res[k], t.mails, per[d])).rsplit(" (", 1)[0] for k in t.res]
        L.append("| " + " | ".join(cells) + " |")
    L.append("")
    return L


def confusions(ctx: ReportContext) -> List[str]:
    """8. Which folders does a method mix up?"""
    t = ctx.test
    L = []
    for k in [m for m in ("history", ctx.best_jev) if m and m in t.res]:
        r = t.res[k]
        conf = Counter((t.mails[i]["folder"], r[i]["pred"] or "(no answer)")
                       for i in range(t.n) if r[i]["pred"] != t.mails[i]["folder"]
                       and not (t.mails[i]["folder"] == config.NO_FOLDER and r[i]["pred"] is None))
        if not conf:
            continue
        if not L:
            L.append("## 8. Most frequent confusions: every answer taken, no threshold (test split)\n")
        L.append(f"**{ctx.names[k]}**\n")
        L.append("| True folder | Answer | Count |")
        L.append("|---|---|---|")
        for (true, answer), c in sorted(conf.items(), key=lambda x: (-x[1], x[0]))[:10]:
            L.append(f"| {true} | {answer} | {c} |")
        L.append("")
    return L


def reading_guide(ctx: ReportContext) -> List[str]:
    L = ["## How to read these results\n"]
    L.append("- **What matters for the product** is the test row of section 2: the share of mails a method can "
             "file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good "
             "the suggestions are, not what can be automated.")
    L.append("- **When little can be filed automatically**, section 1b takes over: it says how often the user "
             "will find the right folder among the few proposed, which is what makes sorting by hand fast.")
    L.append("- A threshold is only worth what the validation split was worth: if the test row falls clearly below "
             "the target, the method is not stable enough to file on its own.")
    L.append(f"- The \"{config.NO_FOLDER}\" mails come from folders the methods were never shown. A method that files "
             "them anyway is confidently wrong: this is the error a user forgives least.")
    L.append("- The expected answers are **the owner's own filing**: if it was itself inconsistent "
             "(the same type of mail in two folders), no method can reach 100%.")
    L.append("- One mailbox is one case. A result measured on it says nothing certain about another mailbox, "
             "another language or another way of filing.")
    return L
