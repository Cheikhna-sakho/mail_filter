"""results_detail.csv: one row per tested mail, with the answer of every method.
Open it in a spreadsheet to look at the errors one by one."""

import csv


def write_detail(path, mails, rules, res) -> None:
    fields = ["message_id", "expected_folder", "sender_address", "subject", "rule", "rule_source"]
    for k in res:
        fields += [f"{k}_prediction", f"{k}_confidence", f"{k}_ok"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i, m in enumerate(mails):
            row = {"message_id": m["message_id"], "expected_folder": m["folder"],
                   "sender_address": m["sender_address"], "subject": m["subject"],
                   "rule": rules[i]["pred"] or "", "rule_source": rules[i]["source"] or ""}
            for k, r in res.items():
                row[f"{k}_prediction"] = r[i]["pred"] or ""
                row[f"{k}_confidence"] = f"{r[i]['confidence']:.3f}"
                row[f"{k}_ok"] = "yes" if r[i]["pred"] == m["folder"] else "no"
            w.writerow(row)
