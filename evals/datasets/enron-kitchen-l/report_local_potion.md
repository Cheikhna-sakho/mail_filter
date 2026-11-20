# Automatic mail sorting test

- Dataset: `datasets/enron-kitchen-l/mails.csv`, **35 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 1301 filed + 389 "(no folder)", **validation** 378 filed + 186 "(no folder)", **test** 523 filed + 41 "(no folder)"
- Tested here: 564 validation mails (thresholds are chosen there) and 564 test mails (they are verified there)
- History: `minishlab/potion-multilingual-128M` (computed on this computer, nothing sent), 5 nearest neighbors
- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 2.9% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 523 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 6.9% [5.0–9.4] (36/523) | 55.6% [39.6–70.5] (20/36) | $0 | ~0 ms |
| History (nearest neighbors) | 100.0% [99.3–100.0] (523/523) | **40.2% [36.0–44.4] (210/523)** | $0.0000 | 1 ms |

**On the 487 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- History (nearest neighbors): 40.0% [35.8–44.5] (195/487)

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 523 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 3.8% [2.5–5.8] (20/523) | **3.8% [2.5–5.8] (20/523)** | 0.1 |
| History (nearest neighbors) | 40.2% [36.0–44.4] (210/523) | **58.7% [54.4–62.8] (307/523)** | 2.7 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | none reaches the target | — | — | — | — | — |

- History (nearest neighbors): no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.00):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 46.8% [42.7–50.9] (264/564) | 45.1% [39.2–51.1] (119/264) |  |
| 0.55 | 46.5% [42.4–50.6] (262/564) | 44.7% [38.8–50.7] (117/262) |  |
| 0.60 | 38.3% [34.4–42.4] (216/564) | 51.4% [44.8–58.0] (111/216) |  |
| 0.65 | 24.5% [21.1–28.2] (138/564) | 56.5% [48.2–64.5] (78/138) |  |
| 0.70 | 23.6% [20.3–27.3] (133/564) | 54.9% [46.4–63.1] (73/133) |  |
| 0.75 | 23.0% [19.8–26.7] (130/564) | 54.6% [46.0–62.9] (71/130) |  |
| 0.80 | 17.7% [14.8–21.1] (100/564) | 64.0% [54.2–72.7] (64/100) |  |
| 0.85 | 7.4% [5.6–9.9] (42/564) | 83.3% [69.4–91.7] (35/42) |  |
| 0.90 | 7.3% [5.4–9.7] (41/564) | 82.9% [68.7–91.5] (34/41) |  |
| 0.95 | 7.3% [5.4–9.7] (41/564) | 82.9% [68.7–91.5] (34/41) |  |
| 0.98 | 7.3% [5.4–9.7] (41/564) | 82.9% [68.7–91.5] (34/41) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 24.8% [20.4–29.7] (82/331) |
| 0.5 – 0.7 | 46.3% [38.4–54.3] (68/147) |
| 0.7 – 0.9 | 62.7% [49.0–74.7] (32/51) |
| 0.9 – 1.0 | 80.0% [64.1–90.0] (28/35) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): `_americas/julie`, `_americas/tammie`. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history never files | 11.9% [9.5–14.8] (67/564) | 76.1% [64.7–84.7] (51/67) | **6.4% [4.6–8.7] (36/564)** | **55.6% [39.6–70.5] (20/36)** | 55.6% [39.6–70.5] (20/36) | 0.0% [0.0–8.6] (0/41) |
| A rule files only if the history proposes the same folder | history never files, agreement ≥ 0.80 | 4.6% [3.2–6.7] (26/564) | 100.0% [87.1–100.0] (26/26) | **0.4% [0.1–1.3] (2/564)** | **50.0% [9.5–90.5] (1/2)** | 50.0% [9.5–90.5] (1/2) | 0.0% [0.0–8.6] (0/41) |
| A rule files only into a contact folder ⚠ | history never files | 0.4% [0.1–1.3] (2/564) | 0.0% [0.0–65.8] (0/2) | **0.0% [0.0–0.7] (0/564)** | **—** | — | 0.0% [0.0–8.6] (0/41) |
| No rule: the history alone ⚠ | history never files | 0.0% [0.0–0.7] (0/564) | — | **0.0% [0.0–0.7] (0/564)** | **—** | — | 0.0% [0.0–8.6] (0/41) |

- ⚠ A rule files as soon as it applies: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.
- ⚠ A rule files only into a contact folder: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.
- ⚠ No rule: the history alone: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.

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

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | 
|---|---|
| 3 | 34.0% [30.1–38.2] (178/523) |
| 5 | 37.5% [33.4–41.7] (196/523) |
| 10 | 40.0% [35.9–44.2] (209/523) |
| 20 | 44.2% [40.0–48.5] (231/523) |
| 30 | 44.2% [40.0–48.5] (231/523) |
| all | 40.2% [36.0–44.4] (210/523) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | History (nearest neighbors) |
|---|---|---|
| _americas/esvl | 97 | 21.6% [14.6–30.8] |
| _americas/netco_eol | 91 | 48.4% [38.4–58.5] |
| _americas/netco_hr | 82 | 39.0% [29.2–49.8] |
| _americas/netco_restart | 61 | 23.0% [14.2–34.9] |
| _americas/netco_legal | 48 | 60.4% [46.3–73.0] |
| _americas/tammie | 43 | 81.4% [67.4–90.3] |
| _americas/eol | 29 | 51.7% [34.4–68.6] |
| _americas/netco_reg | 16 | 31.2% [14.2–55.6] |
| _americas/netco_canada | 12 | 16.7% [4.7–44.8] |
| _americas/netco_credit | 12 | 16.7% [4.7–44.8] |
| _americas/netco_it | 11 | 9.1% [1.6–37.7] |
| _americas/sec | 6 | 33.3% [9.7–70.0] |
| _americas/it | 5 | 80.0% [37.6–96.4] |
| _americas/netco_portland | 5 | 20.0% [3.6–62.4] |
| _americas/asset_marketing | 2 | 50.0% [9.5–90.5] |
| _americas/mrha | 2 | 50.0% [9.5–90.5] |
| _americas/portland | 1 | 100.0% [20.7–100.0] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| _americas/netco_hr | _americas/esvl | 23 |
| (no folder) | _americas/ooc | 22 |
| _americas/netco_eol | _americas/eol | 14 |
| _americas/esvl | _americas/it | 10 |
| _americas/netco_restart | _americas/esvl | 10 |
| _americas/esvl | _americas/ooc | 9 |
| _americas/esvl | _americas/mrha/ooc | 8 |
| _americas/netco_eol | _americas/esvl | 8 |
| _americas/netco_hr | _americas/portland | 8 |
| _americas/esvl | _americas/asset_marketing | 7 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
