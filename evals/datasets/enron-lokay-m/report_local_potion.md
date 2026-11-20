# Automatic mail sorting test

- Dataset: `datasets/enron-lokay-m/mails.csv`, **9 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 563 filed + 74 "(no folder)", **validation** 169 filed + 43 "(no folder)", **test** 173 filed + 40 "(no folder)"
- Tested here: 212 validation mails (thresholds are chosen there) and 213 test mails (they are verified there)
- History: `minishlab/potion-multilingual-128M` (computed on this computer, nothing sent), 5 nearest neighbors
- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 11.1% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 173 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 41.0% [34.0–48.5] (71/173) | 95.8% [88.3–98.6] (68/71) | $0 | ~0 ms |
| History (nearest neighbors) | 50.3% [42.9–57.7] (87/173) | **86.2% [77.4–91.9] (75/87)** | $0.0000 | 1 ms |

**On the 102 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- History (nearest neighbors): 34.3% [25.8–43.9] (35/102)

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 173 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 39.3% [32.3–46.7] (68/173) | **39.3% [32.3–46.7] (68/173)** | 0.4 |
| History (nearest neighbors) | 43.4% [36.2–50.8] (75/173) | **45.7% [38.4–53.1] (79/173)** | 0.6 |
| History, every neighbor votes (no similarity floor) | 67.1% [59.7–73.6] (116/173) | **88.4% [82.8–92.4] (153/173)** | 2.2 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- The first History row keeps the similarity floor chosen for filing (0.70); the second lets every neighbor vote.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | 0.85 (similarity floor 0.70) | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) | **8.5% [5.4–13.0] (18/213)** | **100.0% [82.4–100.0] (18/18)** | 0.0% [0.0–8.8] (0/40) |

- History (nearest neighbors): the target holds on the test split (100.0% ≥ 95.0%).

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.70):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 23.6% [18.4–29.7] (50/212) | 84.0% [71.5–91.7] (42/50) |  |
| 0.55 | 20.8% [15.8–26.7] (44/212) | 84.1% [70.6–92.1] (37/44) |  |
| 0.60 | 17.5% [12.9–23.1] (37/212) | 89.2% [75.3–95.7] (33/37) |  |
| 0.65 | 17.0% [12.5–22.6] (36/212) | 91.7% [78.2–97.1] (33/36) |  |
| 0.70 | 17.0% [12.5–22.6] (36/212) | 91.7% [78.2–97.1] (33/36) |  |
| 0.75 | 16.0% [11.7–21.6] (34/212) | 91.2% [77.0–97.0] (31/34) |  |
| 0.80 | 13.2% [9.3–18.4] (28/212) | 92.9% [77.4–98.0] (26/28) |  |
| 0.85 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) | ← kept |
| 0.90 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) |  |
| 0.95 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) |  |
| 0.98 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 75.5% [62.4–85.1] (40/53) |
| 0.5 – 0.7 | 54.5% [28.0–78.7] (6/11) |
| 0.7 – 0.9 | 91.7% [64.6–98.5] (11/12) |
| 0.9 – 1.0 | 100.0% [82.4–100.0] (18/18) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): none. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history ≥ 0.85 | 32.5% [26.6–39.1] (69/212) | 82.6% [72.0–89.8] (57/69) | **40.8% [34.5–47.6] (87/213)** | **90.8% [82.9–95.3] (79/87)** | 89.5% [80.6–94.6] (68/76) | 12.5% [5.5–26.1] (5/40) |
| A rule files only if the history proposes the same folder | history ≥ 0.98, agreement ≥ 0.00 | 18.9% [14.2–24.7] (40/212) | 95.0% [83.5–98.6] (38/40) | **24.4% [19.1–30.6] (52/213)** | **98.1% [89.9–99.7] (51/52)** | 97.6% [87.4–99.6] (40/41) | 0.0% [0.0–8.8] (0/40) |
| A rule files only into a contact folder | history ≥ 0.98 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) | **8.5% [5.4–13.0] (18/213)** | **100.0% [82.4–100.0] (18/18)** | — | 0.0% [0.0–8.8] (0/40) |
| No rule: the history alone | history ≥ 0.98 | 11.8% [8.1–16.8] (25/212) | 96.0% [80.5–99.3] (24/25) | **8.5% [5.4–13.0] (18/213)** | **100.0% [82.4–100.0] (18/18)** | — | 0.0% [0.0–8.8] (0/40) |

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

## 6. History: how many filed mails are needed per folder? (test split)

Each folder only keeps its N most recent mails older than the tested mail.

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | Filed at the threshold kept (0.85) | Correct among filed |
|---|---|---|---|
| 3 | 10.4% [6.7–15.8] (18/173) | 0.0% [0.0–1.8] (0/213) | — |
| 5 | 15.0% [10.5–21.1] (26/173) | 0.0% [0.0–1.8] (0/213) | — |
| 10 | 25.4% [19.5–32.4] (44/173) | 0.9% [0.3–3.4] (2/213) | 100.0% [34.2–100.0] (2/2) |
| 20 | 35.3% [28.5–42.6] (61/173) | 2.8% [1.3–6.0] (6/213) | 100.0% [61.0–100.0] (6/6) |
| 30 | 38.2% [31.2–45.6] (66/173) | 3.3% [1.6–6.6] (7/213) | 100.0% [64.6–100.0] (7/7) |
| all | 43.4% [36.2–50.8] (75/173) | 8.5% [5.4–13.0] (18/213) | 100.0% [82.4–100.0] (18/18) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | History (nearest neighbors) |
|---|---|---|
| publications | 51 | 60.8% [47.1–73.0] |
| tw_commercial_group | 33 | 24.2% [12.8–41.0] |
| corporate | 26 | 23.1% [11.0–42.1] |
| systems | 22 | 27.3% [13.2–48.2] |
| hea_nesa | 14 | 85.7% [60.1–96.0] |
| articles | 12 | 58.3% [32.0–80.7] |
| enron_t_s | 10 | 20.0% [5.7–51.0] |
| enron_travel_club | 5 | 60.0% [23.1–88.2] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| tw_commercial_group | (no answer) | 24 |
| publications | (no answer) | 18 |
| corporate | (no answer) | 17 |
| systems | (no answer) | 16 |
| articles | (no answer) | 4 |
| enron_t_s | (no answer) | 4 |
| (no folder) | tw_commercial_group | 3 |
| enron_t_s | articles | 2 |
| hea_nesa | (no answer) | 2 |
| (no folder) | articles | 1 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
