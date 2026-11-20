# Automatic mail sorting test

- Dataset: `datasets/enron-lokay-m/mails.csv`, **9 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 563 filed + 74 "(no folder)", **validation** 169 filed + 43 "(no folder)", **test** 173 filed + 40 "(no folder)"
- Tested here: 212 validation mails (thresholds are chosen there) and 213 test mails (they are verified there)
- Jev: `jev-1.13.0` · LLM: `mistral-small-latest` (https://api.mistral.ai/v1) · History: `mistral-embed`, 5 nearest neighbors
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 11.1% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 173 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 41.0% [34.0–48.5] (71/173) | 95.8% [88.3–98.6] (68/71) | $0 | ~0 ms |
| Jev, French criteria | 100.0% [97.8–100.0] (173/173) | **60.7% [53.3–67.7] (105/173)** | $0.0367 | 622 ms |
| Jev, English criteria | 100.0% [97.8–100.0] (173/173) | **57.8% [50.4–64.9] (100/173)** | $0.0338 | 674 ms |
| LLM (mistral-small-latest) | 100.0% [97.8–100.0] (173/173) | **45.1% [37.9–52.5] (78/173)** | $0.0585 | 915 ms |
| History (nearest neighbors) | 100.0% [97.8–100.0] (173/173) | **80.9% [74.4–86.1] (140/173)** | $0.0303 | 72 ms |

**On the 102 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- Jev, French criteria: 66.7% [57.1–75.1] (68/102)
- Jev, English criteria: 64.7% [55.1–73.3] (66/102)
- LLM (mistral-small-latest): 50.0% [40.5–59.5] (51/102)
- History (nearest neighbors): 72.5% [63.2–80.3] (74/102)

> LLM cost computed with a default price ($0.10 / $0.30 per million tokens): set `LLM_INPUT_PRICE` and `LLM_OUTPUT_PRICE` to the real price of your model.

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 173 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 39.3% [32.3–46.7] (68/173) | **39.3% [32.3–46.7] (68/173)** | 0.4 |
| Jev, French criteria | 60.7% [53.3–67.7] (105/173) | **76.3% [69.4–82.0] (132/173)** | 3.0 |
| Jev, English criteria | 57.8% [50.4–64.9] (100/173) | **74.0% [67.0–80.0] (128/173)** | 3.0 |
| LLM (mistral-small-latest) | 43.9% [36.7–51.4] (76/173) | **77.5% [70.7–83.0] (134/173)** | 3.0 |
| History (nearest neighbors) | 80.9% [74.4–86.1] (140/173) | **92.5% [87.6–95.6] (160/173)** | 1.7 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- Jev: its 3 most probable folders, its own choice first.
- LLM: a second question asking for its 3 most likely folders in order. Its first suggestion can therefore differ from its single answer of the table above, and this second question is not in the cost column.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | 0.85 (similarity floor 0.00) | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) | **38.0% [31.8–44.7] (81/213)** | **96.3% [89.7–98.7] (78/81)** | 2.5% [0.4–12.9] (1/40) |
| Jev, English criteria | none reaches the target | — | — | — | — | — |
| LLM (mistral-small-latest) | none reaches the target | — | — | — | — | — |

- History (nearest neighbors): the target holds on the test split (96.3% ≥ 95.0%).
- Jev, English criteria: no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.
- LLM (mistral-small-latest): no threshold reaches 95.0% on the validation split. It cannot file on its own; at best it suggests.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.00):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 86.3% [81.0–90.3] (183/212) | 74.3% [67.5–80.1] (136/183) |  |
| 0.55 | 86.3% [81.0–90.3] (183/212) | 74.3% [67.5–80.1] (136/183) |  |
| 0.60 | 74.5% [68.3–79.9] (158/212) | 80.4% [73.5–85.8] (127/158) |  |
| 0.65 | 58.0% [51.3–64.5] (123/212) | 87.0% [79.9–91.8] (107/123) |  |
| 0.70 | 58.0% [51.3–64.5] (123/212) | 87.0% [79.9–91.8] (107/123) |  |
| 0.75 | 58.0% [51.3–64.5] (123/212) | 87.0% [79.9–91.8] (107/123) |  |
| 0.80 | 53.3% [46.6–59.9] (113/212) | 89.4% [82.4–93.8] (101/113) |  |
| 0.85 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) | ← kept |
| 0.90 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) |  |
| 0.95 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) |  |
| 0.98 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) |  |

**Jev, English criteria, validation split, every threshold tried**:

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 77.4% [71.3–82.5] (164/212) | 61.0% [53.3–68.1] (100/164) |  |
| 0.55 | 70.8% [64.3–76.5] (150/212) | 64.7% [56.7–71.9] (97/150) |  |
| 0.60 | 65.1% [58.5–71.2] (138/212) | 65.9% [57.7–73.3] (91/138) |  |
| 0.65 | 59.9% [53.2–66.3] (127/212) | 66.9% [58.4–74.5] (85/127) |  |
| 0.70 | 56.6% [49.9–63.1] (120/212) | 68.3% [59.6–76.0] (82/120) |  |
| 0.75 | 53.3% [46.6–59.9] (113/212) | 69.0% [60.0–76.8] (78/113) |  |
| 0.80 | 50.5% [43.8–57.1] (107/212) | 70.1% [60.8–77.9] (75/107) |  |
| 0.85 | 43.9% [37.4–50.6] (93/212) | 73.1% [63.3–81.1] (68/93) |  |
| 0.90 | 41.5% [35.1–48.2] (88/212) | 76.1% [66.3–83.8] (67/88) |  |
| 0.95 | 31.6% [25.7–38.1] (67/212) | 82.1% [71.3–89.4] (55/67) |  |
| 0.98 | 23.6% [18.4–29.7] (50/212) | 78.0% [64.8–87.2] (39/50) |  |

**LLM (mistral-small-latest), validation split, every threshold tried**:

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.55 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.60 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.65 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.70 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.75 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.80 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.85 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.90 | 99.5% [97.4–99.9] (211/212) | 47.4% [40.8–54.1] (100/211) |  |
| 0.95 | 96.7% [93.3–98.4] (205/212) | 48.8% [42.0–55.6] (100/205) |  |
| 0.98 | 66.5% [59.9–72.5] (141/212) | 63.1% [54.9–70.6] (89/141) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 23.1% [12.6–38.3] (9/39) |
| 0.5 – 0.7 | 39.0% [25.7–54.3] (16/41) |
| 0.7 – 0.9 | 71.2% [57.7–81.7] (37/52) |
| 0.9 – 1.0 | 96.3% [89.7–98.7] (78/81) |

**Jev, English criteria**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 7.1% [2.0–22.6] (2/28) |
| 0.5 – 0.7 | 40.6% [25.5–57.7] (13/32) |
| 0.7 – 0.9 | 41.7% [30.1–54.3] (25/60) |
| 0.9 – 1.0 | 64.5% [54.4–73.5] (60/93) |

**LLM (mistral-small-latest)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 0.0% [0.0–79.3] (0/1) |
| 0.9 – 1.0 | 36.8% [30.6–43.5] (78/212) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): none. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history ≥ 0.85 | 48.6% [41.9–55.3] (103/212) | 87.4% [79.6–92.5] (90/103) | **52.1% [45.4–58.7] (111/213)** | **90.1% [83.1–94.4] (100/111)** | 89.5% [80.6–94.6] (68/76) | 15.0% [7.1–29.1] (6/40) |
| A rule files only if the history proposes the same folder | history ≥ 0.98, agreement ≥ 0.55 | 42.5% [36.0–49.2] (90/212) | 95.6% [89.1–98.3] (86/90) | **47.4% [40.8–54.1] (101/213)** | **93.1% [86.4–96.6] (94/101)** | 93.9% [85.4–97.6] (62/66) | 10.0% [4.0–23.1] (4/40) |
| A rule files only into a contact folder | history ≥ 0.98 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) | **38.0% [31.8–44.7] (81/213)** | **96.3% [89.7–98.7] (78/81)** | — | 2.5% [0.4–12.9] (1/40) |
| No rule: the history alone | history ≥ 0.98 | 35.8% [29.7–42.5] (76/212) | 97.4% [90.9–99.3] (74/76) | **38.0% [31.8–44.7] (81/213)** | **96.3% [89.7–98.7] (78/81)** | — | 2.5% [0.4–12.9] (1/40) |

- ⚠ A rule files as soon as it applies: no setting reaches 95.0% on the validation split. The row uses the history threshold of section 2, for information only.

Where the rules go wrong on the test split: 8 errors out of 76 rules applied, of which 5 on a "(no folder)" mail (known sender, kind of mail never filed) and 3 between two known folders.

| Folder chosen by the rule | Type | Rules applied | Correct |
|---|---|---|---|
| publications | topic | 34 | 100.0% [89.8–100.0] (34/34) |
| tw_commercial_group | topic | 12 | 58.3% [32.0–80.7] (7/12) |
| hea_nesa | topic | 9 | 100.0% [70.1–100.0] (9/9) |
| corporate | topic | 7 | 85.7% [48.7–97.4] (6/7) |
| enron_travel_club | topic | 5 | 100.0% [56.6–100.0] (5/5) |
| systems | topic | 5 | 100.0% [56.6–100.0] (5/5) |
| enron_t_s | topic | 4 | 50.0% [15.0–85.0] (2/4) |

## 5. Cascade with LLM: rules → Jev → the LLM answers whenever Jev hesitates (test split)

Here every mail is filed (the LLM always answers), so this measures accuracy against cost, not safe automatic filing.

| Jev threshold | Correctly sorted overall | Sent to the LLM | Cost per 1,000 mails | |
|---|---|---|---|---|
| 0.50 | 62.9% [56.2–69.1] (134/213) | 8.9% | $0.0271 |  |
| 0.55 | 62.4% [55.8–68.7] (133/213) | 12.7% | $0.0294 |  |
| 0.60 | 62.0% [55.3–68.2] (132/213) | 13.1% | $0.0297 |  |
| 0.65 | 62.4% [55.8–68.7] (133/213) | 15.0% | $0.0306 |  |
| 0.70 | 62.4% [55.8–68.7] (133/213) | 17.4% | $0.0321 |  |
| 0.75 | 62.0% [55.3–68.2] (132/213) | 21.1% | $0.0342 |  |
| 0.80 | 62.0% [55.3–68.2] (132/213) | 24.4% | $0.0364 |  |
| 0.85 | 61.5% [54.8–67.8] (131/213) | 28.6% | $0.0386 |  |
| 0.90 | 61.0% [54.3–67.3] (130/213) | 36.2% | $0.0430 |  |
| 0.95 | 57.3% [50.6–63.7] (122/213) | 44.1% | $0.0476 |  |
| 0.98 | 56.3% [49.6–62.8] (120/213) | 48.8% | $0.0506 |  |

Reference, LLM alone: 36.6% [30.4–43.3] (78/213) for $0.0585 / 1,000 mails.

## 6. History: how many filed mails are needed per folder? (test split)

Each folder only keeps its N most recent mails older than the tested mail.

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | Filed at the threshold kept (0.85) | Correct among filed |
|---|---|---|---|
| 3 | 67.6% [60.3–74.2] (117/173) | 0.0% [0.0–1.8] (0/213) | — |
| 5 | 71.7% [64.5–77.9] (124/173) | 11.7% [8.1–16.8] (25/213) | 96.0% [80.5–99.3] (24/25) |
| 10 | 79.2% [72.5–84.6] (137/173) | 26.8% [21.3–33.1] (57/213) | 96.5% [88.1–99.0] (55/57) |
| 20 | 80.3% [73.8–85.6] (139/173) | 31.9% [26.0–38.5] (68/213) | 94.1% [85.8–97.7] (64/68) |
| 30 | 80.3% [73.8–85.6] (139/173) | 35.7% [29.6–42.3] (76/213) | 93.4% [85.5–97.2] (71/76) |
| all | 80.9% [74.4–86.1] (140/173) | 38.0% [31.8–44.7] (81/213) | 96.3% [89.7–98.7] (78/81) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | Jev, French criteria | Jev, English criteria | LLM (mistral-small-latest) | History (nearest neighbors) |
|---|---|---|---|---|---|
| publications | 51 | 25.5% [15.5–38.9] | 23.5% [14.0–36.8] | 3.9% [1.1–13.2] | 82.4% [69.7–90.4] |
| tw_commercial_group | 33 | 93.9% [80.4–98.3] | 93.9% [80.4–98.3] | 57.6% [40.8–72.8] | 84.8% [69.1–93.3] |
| corporate | 26 | 57.7% [38.9–74.5] | 53.8% [35.5–71.2] | 61.5% [42.5–77.6] | 76.9% [57.9–89.0] |
| systems | 22 | 68.2% [47.3–83.6] | 68.2% [47.3–83.6] | 54.5% [34.7–73.1] | 63.6% [43.0–80.3] |
| hea_nesa | 14 | 92.9% [68.5–98.7] | 85.7% [60.1–96.0] | 92.9% [68.5–98.7] | 100.0% [78.5–100.0] |
| articles | 12 | 75.0% [46.8–91.1] | 75.0% [46.8–91.1] | 91.7% [64.6–98.5] | 100.0% [75.7–100.0] |
| enron_t_s | 10 | 60.0% [31.3–83.2] | 40.0% [16.8–68.7] | 0.0% [0.0–27.8] | 50.0% [23.7–76.3] |
| enron_travel_club | 5 | 60.0% [23.1–88.2] | 60.0% [23.1–88.2] | 100.0% [56.6–100.0] | 100.0% [56.6–100.0] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| (no folder) | tw_commercial_group | 12 |
| (no folder) | enron_t_s | 11 |
| (no folder) | corporate | 9 |
| publications | articles | 6 |
| (no folder) | systems | 4 |
| systems | tw_commercial_group | 3 |
| (no folder) | enron_travel_club | 2 |
| corporate | enron_t_s | 2 |
| corporate | tw_commercial_group | 2 |
| enron_t_s | corporate | 2 |

**Jev, English criteria**

| True folder | Answer | Count |
|---|---|---|
| publications | training | 24 |
| (no folder) | hea_nesa | 9 |
| (no folder) | tw_commercial_group | 9 |
| publications | articles | 8 |
| (no folder) | systems | 7 |
| (no folder) | corporate | 5 |
| (no folder) | articles | 4 |
| publications | hea_nesa | 4 |
| systems | tw_commercial_group | 4 |
| corporate | enron_t_s | 3 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
