# Automatic mail sorting test

- Dataset: `datasets/enron-lokay-m/mails.csv`, **9 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 563 filed + 74 "(no folder)", **validation** 169 filed + 43 "(no folder)", **test** 173 filed + 40 "(no folder)"
- Tested here: 212 validation mails (thresholds are chosen there) and 213 test mails (they are verified there)
- History: `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (computed on this computer, nothing sent), 5 nearest neighbors
- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 11.1% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 173 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 41.0% [34.0–48.5] (71/173) | 95.8% [88.3–98.6] (68/71) | $0 | ~0 ms |
| History (nearest neighbors) | 65.3% [58.0–72.0] (113/173) | **77.9% [69.4–84.5] (88/113)** | $0.0000 | 604 ms |

**On the 102 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- History (nearest neighbors): 42.2% [33.0–51.9] (43/102)

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 173 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 39.3% [32.3–46.7] (68/173) | **39.3% [32.3–46.7] (68/173)** | 0.4 |
| History (nearest neighbors) | 50.9% [43.5–58.2] (88/173) | **59.0% [51.5–66.0] (102/173)** | 1.0 |
| History, every neighbor votes (no similarity floor) | 68.2% [60.9–74.7] (118/173) | **89.0% [83.5–92.9] (154/173)** | 2.0 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- The first History row keeps the similarity floor chosen for filing (0.70); the second lets every neighbor vote.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | 0.85 (similarity floor 0.70) | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) | **11.3% [7.7–16.2] (24/213)** | **91.7% [74.2–97.7] (22/24)** | 2.5% [0.4–12.9] (1/40) |

- History (nearest neighbors): the target does **not** hold on the test split (91.7% < 95.0%): the threshold chosen on validation was optimistic.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.70):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 30.7% [24.8–37.2] (65/212) | 73.8% [62.0–83.0] (48/65) |  |
| 0.55 | 27.8% [22.2–34.2] (59/212) | 74.6% [62.2–83.9] (44/59) |  |
| 0.60 | 22.6% [17.5–28.7] (48/212) | 79.2% [65.7–88.3] (38/48) |  |
| 0.65 | 17.9% [13.3–23.6] (38/212) | 89.5% [75.9–95.8] (34/38) |  |
| 0.70 | 17.9% [13.3–23.6] (38/212) | 89.5% [75.9–95.8] (34/38) |  |
| 0.75 | 17.5% [12.9–23.1] (37/212) | 89.2% [75.3–95.7] (33/37) |  |
| 0.80 | 14.2% [10.1–19.5] (30/212) | 90.0% [74.4–96.5] (27/30) |  |
| 0.85 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) | ← kept |
| 0.90 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) |  |
| 0.95 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) |  |
| 0.98 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 59.6% [46.7–71.4] (34/57) |
| 0.5 – 0.7 | 69.2% [50.0–83.5] (18/26) |
| 0.7 – 0.9 | 70.0% [48.1–85.5] (14/20) |
| 0.9 – 1.0 | 91.7% [74.2–97.7] (22/24) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): none. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history ≥ 0.85 | 32.5% [26.6–39.1] (69/212) | 82.6% [72.0–89.8] (57/69) | **42.7% [36.3–49.4] (91/213)** | **89.0% [80.9–93.9] (81/91)** | 89.5% [80.6–94.6] (68/76) | 15.0% [7.1–29.1] (6/40) |
| A rule files only if the history proposes the same folder | history ≥ 0.98, agreement ≥ 0.00 | 18.4% [13.8–24.2] (39/212) | 97.4% [86.8–99.5] (38/39) | **28.6% [23.0–35.0] (61/213)** | **93.4% [84.3–97.4] (57/61)** | 95.7% [85.5–98.8] (44/46) | 5.0% [1.4–16.5] (2/40) |
| A rule files only into a contact folder | history ≥ 0.98 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) | **11.3% [7.7–16.2] (24/213)** | **91.7% [74.2–97.7] (22/24)** | — | 2.5% [0.4–12.9] (1/40) |
| No rule: the history alone | history ≥ 0.98 | 10.4% [7.0–15.2] (22/212) | 95.5% [78.2–99.2] (21/22) | **11.3% [7.7–16.2] (24/213)** | **91.7% [74.2–97.7] (22/24)** | — | 2.5% [0.4–12.9] (1/40) |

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
| 3 | 16.2% [11.4–22.4] (28/173) | 0.0% [0.0–1.8] (0/213) | — |
| 5 | 25.4% [19.5–32.4] (44/173) | 0.0% [0.0–1.8] (0/213) | — |
| 10 | 37.0% [30.2–44.4] (64/173) | 0.0% [0.0–1.8] (0/213) | — |
| 20 | 43.4% [36.2–50.8] (75/173) | 1.9% [0.7–4.7] (4/213) | 100.0% [51.0–100.0] (4/4) |
| 30 | 46.2% [39.0–53.7] (80/173) | 6.1% [3.6–10.2] (13/213) | 92.3% [66.7–98.6] (12/13) |
| all | 50.9% [43.5–58.2] (88/173) | 11.3% [7.7–16.2] (24/213) | 91.7% [74.2–97.7] (22/24) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | History (nearest neighbors) |
|---|---|---|
| publications | 51 | 60.8% [47.1–73.0] |
| tw_commercial_group | 33 | 36.4% [22.2–53.4] |
| corporate | 26 | 34.6% [19.4–53.8] |
| systems | 22 | 36.4% [19.7–57.0] |
| hea_nesa | 14 | 100.0% [78.5–100.0] |
| articles | 12 | 91.7% [64.6–98.5] |
| enron_t_s | 10 | 10.0% [1.8–40.4] |
| enron_travel_club | 5 | 40.0% [11.8–76.9] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| tw_commercial_group | (no answer) | 21 |
| corporate | (no answer) | 12 |
| systems | (no answer) | 12 |
| publications | articles | 11 |
| (no folder) | tw_commercial_group | 7 |
| publications | (no answer) | 7 |
| enron_t_s | (no answer) | 4 |
| (no folder) | corporate | 3 |
| enron_travel_club | (no answer) | 3 |
| corporate | systems | 2 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
