# Automatic mail sorting test

- Dataset: `datasets/enron-kitchen-l/mails.csv`, **35 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 1301 filed + 389 "(no folder)", **validation** 378 filed + 186 "(no folder)", **test** 523 filed + 41 "(no folder)"
- Tested here: 564 validation mails (thresholds are chosen there) and 564 test mails (they are verified there)
- Jev: `jev-1.13.0` · LLM: `mistral-small-latest` (https://api.mistral.ai/v1) · History: `mistral-embed`, 5 nearest neighbors
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 2.9% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 523 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 6.9% [5.0–9.4] (36/523) | 55.6% [39.6–70.5] (20/36) | $0 | ~0 ms |
| Jev, French criteria | 100.0% [99.3–100.0] (523/523) | **29.8% [26.1–33.9] (156/523)** | $0.0751 | 482 ms |
| Jev, English criteria | 100.0% [99.3–100.0] (523/523) | **30.2% [26.4–34.3] (158/523)** | $0.0667 | 480 ms |
| LLM (mistral-small-latest) | 96.9% [95.1–98.1] (507/523) | **18.7% [15.6–22.4] (95/507)** | $0.1097 | 628 ms |
| History (nearest neighbors) | 100.0% [99.3–100.0] (523/523) | **49.1% [44.9–53.4] (257/523)** | $0.0258 | 31 ms |

**On the 487 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- Jev, French criteria: 30.8% [26.9–35.0] (150/487)
- Jev, English criteria: 31.2% [27.3–35.5] (152/487)
- LLM (mistral-small-latest): 18.9% [15.7–22.6] (92/487)
- History (nearest neighbors): 49.5% [45.1–53.9] (241/487)

> LLM cost computed with a default price ($0.10 / $0.30 per million tokens): set `LLM_INPUT_PRICE` and `LLM_OUTPUT_PRICE` to the real price of your model.

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 523 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 3.8% [2.5–5.8] (20/523) | **3.8% [2.5–5.8] (20/523)** | 0.1 |
| Jev, French criteria | 29.8% [26.1–33.9] (156/523) | **46.7% [42.4–50.9] (244/523)** | 3.0 |
| Jev, English criteria | 30.2% [26.4–34.3] (158/523) | **46.5% [42.2–50.7] (243/523)** | 3.0 |
| LLM (mistral-small-latest) | 18.4% [15.3–21.9] (96/523) | **25.0% [21.5–28.9] (131/523)** | 2.9 |
| History (nearest neighbors) | 49.1% [44.9–53.4] (257/523) | **69.4% [65.3–73.2] (363/523)** | 2.5 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- Jev: its 3 most probable folders, its own choice first.
- LLM: a second question asking for its 3 most likely folders in order. Its first suggestion can therefore differ from its single answer of the table above, and this second question is not in the cost column.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | none reaches the target | — | — | — | — | — |
| Jev, French criteria | none reaches the target | — | — | — | — | — |
| LLM (mistral-small-latest) | none reaches the target | — | — | — | — | — |

- History (nearest neighbors): no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.
- Jev, French criteria: no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.
- LLM (mistral-small-latest): no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.00):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 58.3% [54.2–62.3] (329/564) | 50.2% [44.8–55.5] (165/329) |  |
| 0.55 | 58.3% [54.2–62.3] (329/564) | 50.2% [44.8–55.5] (165/329) |  |
| 0.60 | 44.1% [40.1–48.3] (249/564) | 57.4% [51.2–63.4] (143/249) |  |
| 0.65 | 32.6% [28.9–36.6] (184/564) | 65.2% [58.1–71.7] (120/184) |  |
| 0.70 | 32.6% [28.9–36.6] (184/564) | 65.2% [58.1–71.7] (120/184) |  |
| 0.75 | 32.6% [28.9–36.6] (184/564) | 65.2% [58.1–71.7] (120/184) |  |
| 0.80 | 24.8% [21.4–28.6] (140/564) | 72.1% [64.2–78.9] (101/140) |  |
| 0.85 | 12.4% [9.9–15.4] (70/564) | 84.3% [74.0–91.0] (59/70) |  |
| 0.90 | 12.4% [9.9–15.4] (70/564) | 84.3% [74.0–91.0] (59/70) |  |
| 0.95 | 12.4% [9.9–15.4] (70/564) | 84.3% [74.0–91.0] (59/70) |  |
| 0.98 | 12.4% [9.9–15.4] (70/564) | 84.3% [74.0–91.0] (59/70) |  |

**Jev, French criteria, validation split, every threshold tried**:

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 62.4% [58.3–66.3] (352/564) | 27.3% [22.9–32.2] (96/352) |  |
| 0.55 | 56.2% [52.1–60.2] (317/564) | 27.8% [23.1–32.9] (88/317) |  |
| 0.60 | 50.4% [46.2–54.5] (284/564) | 28.5% [23.6–34.0] (81/284) |  |
| 0.65 | 45.7% [41.7–49.9] (258/564) | 27.9% [22.8–33.7] (72/258) |  |
| 0.70 | 42.7% [38.7–46.8] (241/564) | 28.2% [22.9–34.2] (68/241) |  |
| 0.75 | 38.3% [34.4–42.4] (216/564) | 29.2% [23.5–35.6] (63/216) |  |
| 0.80 | 33.3% [29.6–37.3] (188/564) | 29.3% [23.2–36.1] (55/188) |  |
| 0.85 | 30.9% [27.2–34.8] (174/564) | 28.2% [22.0–35.3] (49/174) |  |
| 0.90 | 25.7% [22.3–29.5] (145/564) | 27.6% [21.0–35.4] (40/145) |  |
| 0.95 | 22.5% [19.3–26.1] (127/564) | 25.2% [18.5–33.4] (32/127) |  |
| 0.98 | 17.6% [14.6–20.9] (99/564) | 22.2% [15.2–31.4] (22/99) |  |

**LLM (mistral-small-latest), validation split, every threshold tried**:

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.55 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.60 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.65 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.70 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.75 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.80 | 98.8% [97.5–99.4] (557/564) | 19.0% [16.0–22.5] (106/557) |  |
| 0.85 | 98.6% [97.2–99.3] (556/564) | 19.1% [16.0–22.5] (106/556) |  |
| 0.90 | 98.0% [96.5–98.9] (553/564) | 19.2% [16.1–22.7] (106/553) |  |
| 0.95 | 97.2% [95.4–98.2] (548/564) | 19.2% [16.1–22.7] (105/548) |  |
| 0.98 | 39.9% [35.9–44.0] (225/564) | 33.8% [27.9–40.2] (76/225) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 29.9% [24.4–35.9] (72/241) |
| 0.5 – 0.7 | 47.6% [40.2–55.1] (80/168) |
| 0.7 – 0.9 | 63.3% [53.4–72.1] (62/98) |
| 0.9 – 1.0 | 75.4% [62.9–84.8] (43/57) |

**Jev, French criteria**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 14.0% [9.8–19.6] (27/193) |
| 0.5 – 0.7 | 26.8% [20.4–34.3] (41/153) |
| 0.7 – 0.9 | 39.7% [31.6–48.4] (50/126) |
| 0.9 – 1.0 | 41.3% [31.8–51.5] (38/92) |

**LLM (mistral-small-latest)**

| Stated confidence | Actual success rate |
|---|---|
| 0.7 – 0.9 | 0.0% [0.0–27.8] (0/10) |
| 0.9 – 1.0 | 17.7% [14.7–21.1] (95/537) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): `_americas/julie`, `_americas/tammie`. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history never files | 11.9% [9.5–14.8] (67/564) | 76.1% [64.7–84.7] (51/67) | **6.4% [4.6–8.7] (36/564)** | **55.6% [39.6–70.5] (20/36)** | 55.6% [39.6–70.5] (20/36) | 0.0% [0.0–8.6] (0/41) |
| A rule files only if the history proposes the same folder | history never files, agreement ≥ 0.98 | 3.7% [2.4–5.6] (21/564) | 100.0% [84.5–100.0] (21/21) | **0.2% [0.0–1.0] (1/564)** | **0.0% [0.0–79.3] (0/1)** | 0.0% [0.0–79.3] (0/1) | 0.0% [0.0–8.6] (0/41) |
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

## 5. Cascade with LLM: rules → Jev → the LLM answers whenever Jev hesitates (test split)

Here every mail is filed (the LLM always answers), so this measures accuracy against cost, not safe automatic filing.

| Jev threshold | Correctly sorted overall | Sent to the LLM | Cost per 1,000 mails | |
|---|---|---|---|---|
| 0.50 | 28.9% [25.3–32.8] (163/564) | 32.1% | $0.1053 |  |
| 0.55 | 28.9% [25.3–32.8] (163/564) | 39.0% | $0.1127 |  |
| 0.60 | 28.2% [24.6–32.0] (159/564) | 45.4% | $0.1198 |  |
| 0.65 | 26.6% [23.1–30.4] (150/564) | 52.8% | $0.1279 |  |
| 0.70 | 25.4% [21.9–29.1] (143/564) | 56.7% | $0.1320 |  |
| 0.75 | 24.5% [21.1–28.2] (138/564) | 62.1% | $0.1377 |  |
| 0.80 | 23.4% [20.1–27.1] (132/564) | 67.0% | $0.1430 |  |
| 0.85 | 22.0% [18.8–25.6] (124/564) | 73.4% | $0.1499 |  |
| 0.90 | 20.9% [17.8–24.5] (118/564) | 77.8% | $0.1545 |  |
| 0.95 | 20.2% [17.1–23.7] (114/564) | 81.2% | $0.1581 |  |
| 0.98 | 20.0% [16.9–23.5] (113/564) | 84.2% | $0.1614 |  |

Reference, LLM alone: 16.8% [14.0–20.2] (95/564) for $0.1097 / 1,000 mails.

## 6. History: how many filed mails are needed per folder? (test split)

Each folder only keeps its N most recent mails older than the tested mail.

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | 
|---|---|
| 3 | 42.8% [38.7–47.1] (224/523) |
| 5 | 48.2% [43.9–52.5] (252/523) |
| 10 | 49.9% [45.6–54.2] (261/523) |
| 20 | 52.6% [48.3–56.8] (275/523) |
| 30 | 52.4% [48.1–56.6] (274/523) |
| all | 49.1% [44.9–53.4] (257/523) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | Jev, French criteria | Jev, English criteria | LLM (mistral-small-latest) | History (nearest neighbors) |
|---|---|---|---|---|---|
| _americas/esvl | 97 | 0.0% [0.0–3.8] | 0.0% [0.0–3.8] | 0.0% [0.0–3.8] | 26.8% [19.0–36.4] |
| _americas/netco_eol | 91 | 4.4% [1.7–10.8] | 3.3% [1.1–9.2] | 1.1% [0.2–6.0] | 59.3% [49.1–68.9] |
| _americas/netco_hr | 82 | 70.7% [60.1–79.5] | 69.5% [58.9–78.4] | 29.3% [20.5–39.9] | 50.0% [39.4–60.6] |
| _americas/netco_restart | 61 | 21.3% [12.9–33.1] | 21.3% [12.9–33.1] | 14.8% [8.0–25.7] | 36.1% [25.2–48.6] |
| _americas/netco_legal | 48 | 58.3% [44.3–71.2] | 60.4% [46.3–73.0] | 12.5% [5.9–24.7] | 62.5% [48.4–74.8] |
| _americas/tammie | 43 | 67.4% [52.5–79.5] | 74.4% [59.8–85.1] | 81.4% [67.4–90.3] | 86.0% [72.7–93.4] |
| _americas/eol | 29 | 24.1% [12.2–42.1] | 20.7% [9.8–38.4] | 17.2% [7.6–34.5] | 65.5% [47.3–80.1] |
| _americas/netco_reg | 16 | 18.8% [6.6–43.0] | 18.8% [6.6–43.0] | 0.0% [0.0–19.4] | 37.5% [18.5–61.4] |
| _americas/netco_canada | 12 | 33.3% [13.8–60.9] | 33.3% [13.8–60.9] | 33.3% [13.8–60.9] | 0.0% [0.0–24.3] |
| _americas/netco_credit | 12 | 50.0% [25.4–74.6] | 50.0% [25.4–74.6] | 41.7% [19.3–68.0] | 50.0% [25.4–74.6] |
| _americas/netco_it | 11 | 18.2% [5.1–47.7] | 18.2% [5.1–47.7] | 18.2% [5.1–47.7] | 18.2% [5.1–47.7] |
| _americas/sec | 6 | 0.0% [0.0–39.0] | 0.0% [0.0–39.0] | 0.0% [0.0–39.0] | 66.7% [30.0–90.3] |
| _americas/it | 5 | 0.0% [0.0–43.4] | 0.0% [0.0–43.4] | 20.0% [3.6–62.4] | 80.0% [37.6–96.4] |
| _americas/netco_portland | 5 | 0.0% [0.0–43.4] | 0.0% [0.0–43.4] | 0.0% [0.0–43.4] | 20.0% [3.6–62.4] |
| _americas/asset_marketing | 2 | 100.0% [34.2–100.0] | 100.0% [34.2–100.0] | 100.0% [34.2–100.0] | 100.0% [34.2–100.0] |
| _americas/mrha | 2 | 0.0% [0.0–65.8] | 50.0% [9.5–90.5] | 50.0% [9.5–90.5] | 100.0% [34.2–100.0] |
| _americas/portland | 1 | 0.0% [0.0–79.3] | 0.0% [0.0–79.3] | 0.0% [0.0–79.3] | 100.0% [20.7–100.0] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| (no folder) | _americas/ooc | 21 |
| _americas/netco_eol | _americas/eol | 20 |
| _americas/netco_hr | _americas/esvl | 16 |
| _americas/esvl | _americas/eol | 14 |
| _americas/esvl | _americas/ooc | 13 |
| _americas/netco_restart | _americas/netco_eol | 13 |
| _americas/esvl | _americas/it | 9 |
| _americas/esvl | _americas/portland | 7 |
| _americas/esvl | _americas/tammie | 6 |
| _americas/netco_legal | _americas/esvl | 6 |

**Jev, French criteria**

| True folder | Answer | Count |
|---|---|---|
| _americas/esvl | _americas/netco_hr | 20 |
| (no folder) | _americas/press1 | 19 |
| _americas/netco_eol | _americas/it | 15 |
| _americas/esvl | _americas/netco_legal | 12 |
| _americas/netco_eol | _americas/eol | 11 |
| _americas/netco_eol | _americas/netco_legal | 11 |
| _americas/netco_reg | _americas/regulatory | 10 |
| _americas/netco_hr | _americas/ooc | 8 |
| _americas/esvl | _americas/ees | 7 |
| _americas/netco_eol | _americas/netco_hr | 7 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
