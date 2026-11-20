# Automatic mail sorting test

- Dataset: `datasets/enron-kitchen-l/mails.csv`, **35 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 1301 filed + 389 "(no folder)", **validation** 378 filed + 186 "(no folder)", **test** 523 filed + 41 "(no folder)"
- Tested here: 564 validation mails (thresholds are chosen there) and 564 test mails (they are verified there)
- History: `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (computed on this computer, nothing sent), 5 nearest neighbors
- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 2.9% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 523 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 6.9% [5.0–9.4] (36/523) | 55.6% [39.6–70.5] (20/36) | $0 | ~0 ms |
| History (nearest neighbors) | 5.7% [4.0–8.1] (30/523) | **70.0% [52.1–83.3] (21/30)** | $0.0000 | 518 ms |

**On the 487 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- History (nearest neighbors): 4.1% [2.7–6.3] (20/487)

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 523 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 3.8% [2.5–5.8] (20/523) | **3.8% [2.5–5.8] (20/523)** | 0.1 |
| History (nearest neighbors) | 4.0% [2.6–6.1] (21/523) | **4.4% [2.9–6.5] (23/523)** | 0.1 |
| History, every neighbor votes (no similarity floor) | 32.5% [28.6–36.6] (170/523) | **53.5% [49.3–57.8] (280/523)** | 2.8 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- The first History row keeps the similarity floor chosen for filing (0.90); the second lets every neighbor vote.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | 0.50 (similarity floor 0.90) | 3.7% [2.4–5.6] (21/564) | 95.2% [77.3–99.2] (20/21) | **0.5% [0.2–1.6] (3/564)** | **66.7% [20.8–93.9] (2/3)** | 2.4% [0.4–12.6] (1/41) |

- History (nearest neighbors): the target does **not** hold on the test split (66.7% < 95.0%): the threshold chosen on validation was optimistic.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.90):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 3.7% [2.4–5.6] (21/564) | 95.2% [77.3–99.2] (20/21) | ← kept |
| 0.55 | 3.7% [2.4–5.6] (21/564) | 95.2% [77.3–99.2] (20/21) |  |
| 0.60 | 3.0% [1.9–4.8] (17/564) | 100.0% [81.6–100.0] (17/17) |  |
| 0.65 | 3.0% [1.9–4.8] (17/564) | 100.0% [81.6–100.0] (17/17) |  |
| 0.70 | 3.0% [1.9–4.8] (17/564) | 100.0% [81.6–100.0] (17/17) |  |
| 0.75 | 3.0% [1.9–4.8] (17/564) | 100.0% [81.6–100.0] (17/17) |  |
| 0.80 | 2.7% [1.6–4.3] (15/564) | 100.0% [79.6–100.0] (15/15) |  |
| 0.85 | 2.5% [1.5–4.1] (14/564) | 100.0% [78.5–100.0] (14/14) |  |
| 0.90 | 2.5% [1.5–4.1] (14/564) | 100.0% [78.5–100.0] (14/14) |  |
| 0.95 | 2.5% [1.5–4.1] (14/564) | 100.0% [78.5–100.0] (14/14) |  |
| 0.98 | 2.5% [1.5–4.1] (14/564) | 100.0% [78.5–100.0] (14/14) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 57.6% [40.8–72.8] (19/33) |
| 0.5 – 0.7 | 50.0% [9.5–90.5] (1/2) |
| 0.7 – 0.9 | 100.0% [20.7–100.0] (1/1) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): `_americas/julie`, `_americas/tammie`. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history ≥ 0.50 | 12.9% [10.4–16.0] (73/564) | 76.7% [65.8–84.9] (56/73) | **6.9% [5.1–9.3] (39/564)** | **56.4% [41.0–70.7] (22/39)** | 55.6% [39.6–70.5] (20/36) | 2.4% [0.4–12.6] (1/41) |
| A rule files only if the history proposes the same folder | history ≥ 0.55, agreement ≥ 0.00 | 4.1% [2.7–6.0] (23/564) | 95.7% [79.0–99.2] (22/23) | **0.7% [0.3–1.8] (4/564)** | **75.0% [30.1–95.4] (3/4)** | 100.0% [20.7–100.0] (1/1) | 2.4% [0.4–12.6] (1/41) |
| A rule files only into a contact folder ⚠ | history ≥ 0.50 | 4.1% [2.7–6.0] (23/564) | 87.0% [67.9–95.5] (20/23) | **0.5% [0.2–1.6] (3/564)** | **66.7% [20.8–93.9] (2/3)** | — | 2.4% [0.4–12.6] (1/41) |
| No rule: the history alone | history ≥ 0.55 | 3.7% [2.4–5.6] (21/564) | 95.2% [77.3–99.2] (20/21) | **0.5% [0.2–1.6] (3/564)** | **66.7% [20.8–93.9] (2/3)** | — | 2.4% [0.4–12.6] (1/41) |

- ⚠ A rule files as soon as it applies: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.
- ⚠ A rule files only into a contact folder: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.

Where the rules go wrong on the test split: 16 errors out of 36 rules applied, of which 0 on a "(no folder)" mail (known sender, kind of mail never filed) and 16 between two known folders.

| Folder chosen by the rule | Type | Rules applied | Correct |
|---|---|---|---|
| _americas/esvl | topic | 10 | 30.0% [10.8–60.3] (3/10) |
| _americas/netco_restart | topic | 9 | 77.8% [45.3–93.7] (7/9) |
| _americas/netco_hr | topic | 5 | 100.0% [56.6–100.0] (5/5) |
| _americas/it | topic | 3 | 66.7% [20.8–93.9] (2/3) |
| _americas/eol | topic | 2 | 50.0% [9.5–90.5] (1/2) |
| _americas/netco_eol | topic | 2 | 100.0% [34.2–100.0] (2/2) |
| _americas/asset_marketing | topic | 1 | 0.0% [0.0–79.3] (0/1) |
| _americas/business_plans | topic | 1 | 0.0% [0.0–79.3] (0/1) |
| _americas/east_power | topic | 1 | 0.0% [0.0–79.3] (0/1) |
| _americas/netco_legal | topic | 1 | 0.0% [0.0–79.3] (0/1) |
| _americas/regulatory | topic | 1 | 0.0% [0.0–79.3] (0/1) |

## 6. History: how many filed mails are needed per folder? (test split)

Each folder only keeps its N most recent mails older than the tested mail.

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | Filed at the threshold kept (0.50) | Correct among filed |
|---|---|---|---|
| 3 | 1.9% [1.0–3.5] (10/523) | 0.0% [0.0–0.7] (0/564) | — |
| 5 | 3.1% [1.9–4.9] (16/523) | 0.0% [0.0–0.7] (0/564) | — |
| 10 | 3.6% [2.3–5.6] (19/523) | 0.2% [0.0–1.0] (1/564) | 0.0% [0.0–79.3] (0/1) |
| 20 | 4.4% [2.9–6.5] (23/523) | 0.5% [0.2–1.6] (3/564) | 66.7% [20.8–93.9] (2/3) |
| 30 | 4.6% [3.1–6.7] (24/523) | 1.1% [0.5–2.3] (6/564) | 66.7% [30.0–90.3] (4/6) |
| all | 4.0% [2.6–6.1] (21/523) | 0.5% [0.2–1.6] (3/564) | 66.7% [20.8–93.9] (2/3) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | History (nearest neighbors) |
|---|---|---|
| _americas/esvl | 97 | 0.0% [0.0–3.8] |
| _americas/netco_eol | 91 | 3.3% [1.1–9.2] |
| _americas/netco_hr | 82 | 1.2% [0.2–6.6] |
| _americas/netco_restart | 61 | 9.8% [4.6–19.8] |
| _americas/netco_legal | 48 | 2.1% [0.4–10.9] |
| _americas/tammie | 43 | 14.0% [6.6–27.3] |
| _americas/eol | 29 | 6.9% [1.9–22.0] |
| _americas/netco_reg | 16 | 6.2% [1.1–28.3] |
| _americas/netco_canada | 12 | 0.0% [0.0–24.3] |
| _americas/netco_credit | 12 | 0.0% [0.0–24.3] |
| _americas/netco_it | 11 | 0.0% [0.0–25.9] |
| _americas/sec | 6 | 16.7% [3.0–56.4] |
| _americas/it | 5 | 0.0% [0.0–43.4] |
| _americas/netco_portland | 5 | 0.0% [0.0–43.4] |
| _americas/asset_marketing | 2 | 0.0% [0.0–65.8] |
| _americas/mrha | 2 | 0.0% [0.0–65.8] |
| _americas/portland | 1 | 0.0% [0.0–79.3] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| _americas/esvl | (no answer) | 96 |
| _americas/netco_eol | (no answer) | 87 |
| _americas/netco_hr | (no answer) | 81 |
| _americas/netco_restart | (no answer) | 54 |
| _americas/netco_legal | (no answer) | 47 |
| _americas/tammie | (no answer) | 33 |
| _americas/eol | (no answer) | 26 |
| _americas/netco_reg | (no answer) | 15 |
| _americas/netco_credit | (no answer) | 12 |
| _americas/netco_canada | (no answer) | 11 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
