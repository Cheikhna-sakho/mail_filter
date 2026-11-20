"""results_detail.csv: one row per tested mail, with the answer of every method.
Open it in a spreadsheet to look at the errors one by one."""

import csv

from app.evaluation.metrics import is_correct, suggestions


def write_detail(path, splits) -> None:
    """`splits`: [(name, Split)], validation then test."""
    methods = list(splits[0][1].res)
    fields = ["split", "message_id", "date", "expected_folder", "original_folder", "sender_address", "subject",
              "rule", "rule_source"]
    for k in methods:
        fields += [f"{k}_prediction", f"{k}_confidence", f"{k}_ok", f"{k}_top"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for name, split in splits:
            for i, m in enumerate(split.mails):
                row = {"split": name, "message_id": m["message_id"], "date": m["date"],
                       "expected_folder": m["folder"], "original_folder": m.get("original_folder", ""),
                       "sender_address": m["sender_address"], "subject": m["subject"],
                       "rule": split.rules[i]["pred"] or "", "rule_source": split.rules[i]["source"] or ""}
                for k in methods:
                    r = split.res[k][i]
                    row[f"{k}_prediction"] = r["pred"] or ""
                    row[f"{k}_confidence"] = f"{r['confidence']:.3f}"
                    row[f"{k}_ok"] = "yes" if is_correct(r, m) else "no"
                    row[f"{k}_top"] = " | ".join(suggestions(r))
                w.writerow(row)
