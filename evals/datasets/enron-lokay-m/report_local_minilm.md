# Automatic mail sorting test

- Dataset: `datasets/enron-lokay-m/mails.csv`, **9 folders** + the "(no folder)" class (mails that must stay "to sort")
- Temporal split, oldest mails first: **history** 563 filed + 74 "(no folder)", **validation** 169 filed + 43 "(no folder)", **test** 173 filed + 40 "(no folder)"
- Tested here: 212 validation mails (thresholds are chosen there) and 213 test mails (they are verified there)
- History: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (computed on this computer, nothing sent), 5 nearest neighbors
- **Rules and history only** (`--history-only`): neither Jev nor the LLM was called
- **Chronological mode**: the rules and the history only see the mails received before the tested mail
- At random, 11.1% of the filed mails would be correctly sorted.
- Every rate reads `rate [95% confidence interval] (count/total)`. The interval (Wilson) says how far the true rate may be from the one measured on so few mails.

## 1. Overview: every answer taken, no threshold (test split)

On the 173 test mails that have a folder. The "(no folder)" mails come in section 2: without a threshold, a method that always answers gets them all wrong.

| Method | Mails answered | Correctly sorted among those answered | Cost per 1,000 mails | Median time / mail |
|---|---|---|---|---|
| Sender rules (no AI) | 41.0% [34.0–48.5] (71/173) | 95.8% [88.3–98.6] (68/71) | $0 | ~0 ms |
| History (nearest neighbors) | 41.6% [34.5–49.1] (72/173) | **90.3% [81.3–95.2] (65/72)** | $0.0000 | 40 ms |

**On the 102 mails that no rule covers** (the real work of a model), correctly sorted among all of them:

- History (nearest neighbors): 28.4% [20.6–37.8] (29/102)

## 1b. Suggestions: is the right folder among the first 3 proposed? (test split)

On the same 173 test mails that have a folder, **all of them in the denominator**: a mail for which a method proposes nothing counts as a miss. This is what the "to sort" screen needs: the user picks among the folders proposed instead of searching the whole list. A "(no folder)" mail has no right suggestion and is left out.

| Method | First suggestion is right | Right folder among the first 3 | Folders proposed per mail (average) |
|---|---|---|---|
| Sender rules (no AI): one folder at most | 39.3% [32.3–46.7] (68/173) | **39.3% [32.3–46.7] (68/173)** | 0.4 |
| History (nearest neighbors) | 37.6% [30.7–45.0] (65/173) | **39.3% [32.3–46.7] (68/173)** | 0.5 |
| History, every neighbor votes (no similarity floor) | 67.1% [59.7–73.6] (116/173) | **86.1% [80.2–90.5] (149/173)** | 2.1 |

- History proposes the folders of its 5 nearest neighbors, heaviest vote first: when they all sit in one folder, it proposes that one only.
- The first History row keeps the similarity floor chosen for filing (0.70); the second lets every neighbor vote.

## 2. Filing automatically: threshold chosen on validation, verified on test

A method **files** a mail when its confidence reaches the threshold; otherwise the mail stays "to sort". For each method, the threshold kept is the lowest one that gives at least **95.0% of correct mails among those filed** on the validation split (and files at least 20 of them). It is then applied, once, to the test split: that row is the result.

| Method | Threshold | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|
| History (nearest neighbors) | 0.60 (similarity floor 0.70) | 11.3% [7.7–16.3] (24/212) | 95.8% [79.8–99.3] (23/24) | **8.5% [5.4–13.0] (18/213)** | **94.4% [74.2–99.0] (17/18)** | 0.0% [0.0–8.8] (0/40) |

- History (nearest neighbors): the target does **not** hold on the test split (94.4% < 95.0%): the threshold chosen on validation was optimistic.

Read the interval before the rate: with a few dozen filed mails, "100%" may well be 90% in real life.

**History (nearest neighbors), validation split, every threshold tried** (similarity floor 0.70):

| Threshold | Filed | Correct among filed | |
|---|---|---|---|
| 0.50 | 13.7% [9.7–19.0] (29/212) | 89.7% [73.6–96.4] (26/29) |  |
| 0.55 | 12.7% [8.9–17.9] (27/212) | 88.9% [71.9–96.1] (24/27) |  |
| 0.60 | 11.3% [7.7–16.3] (24/212) | 95.8% [79.8–99.3] (23/24) | ← kept |
| 0.65 | 9.9% [6.6–14.7] (21/212) | 95.2% [77.3–99.2] (20/21) |  |
| 0.70 | 9.9% [6.6–14.7] (21/212) | 95.2% [77.3–99.2] (20/21) |  |
| 0.75 | 9.9% [6.6–14.7] (21/212) | 95.2% [77.3–99.2] (20/21) |  |
| 0.80 | 7.1% [4.3–11.3] (15/212) | 93.3% [70.2–98.8] (14/15) |  |
| 0.85 | 6.6% [4.0–10.8] (14/212) | 100.0% [78.5–100.0] (14/14) |  |
| 0.90 | 6.6% [4.0–10.8] (14/212) | 100.0% [78.5–100.0] (14/14) |  |
| 0.95 | 6.6% [4.0–10.8] (14/212) | 100.0% [78.5–100.0] (14/14) |  |
| 0.98 | 6.6% [4.0–10.8] (14/212) | 100.0% [78.5–100.0] (14/14) |  |

## 3. Calibration: is a method right as often as it claims? (test split)

Mails grouped by the confidence the method stated. Well calibrated: the success rate of a group falls inside its confidence range. Overconfident: it falls below.

**History (nearest neighbors)**

| Stated confidence | Actual success rate |
|---|---|
| 0.0 – 0.5 | 77.4% [64.5–86.5] (41/53) |
| 0.5 – 0.7 | 100.0% [72.2–100.0] (10/10) |
| 0.7 – 0.9 | 80.0% [37.6–96.4] (4/5) |
| 0.9 – 1.0 | 100.0% [72.2–100.0] (10/10) |

## 4. Cascade without LLM: rules → history → otherwise "to sort", four ways of using the rules

A rule has no confidence: nothing holds it back when it is wrong. Each row is one way of using the rules. Its settings are those that file the most validation mails with at least 95.0% correct among filed (the strictest ones when several file as many); they are then applied once to the test split.

Contact folders (column `type` of `folders.csv`, declared by hand): none. Every other folder is a topic folder.

| Use of the rules | Settings | Validation: filed | Validation: correct among filed | **Test: filed** | **Test: correct among filed** | Test: filed by a rule, and correct | Test: "(no folder)" mails filed anyway |
|---|---|---|---|---|---|---|---|
| A rule files as soon as it applies ⚠ | history ≥ 0.60 | 33.0% [27.0–39.6] (70/212) | 82.9% [72.4–89.9] (58/70) | **41.8% [35.4–48.5] (89/213)** | **89.9% [81.9–94.6] (80/89)** | 89.5% [80.6–94.6] (68/76) | 12.5% [5.5–26.1] (5/40) |
| A rule files only if the history proposes the same folder | history ≥ 0.98, agreement ≥ 0.00 | 13.2% [9.3–18.4] (28/212) | 96.4% [82.3–99.4] (27/28) | **21.6% [16.6–27.6] (46/213)** | **95.7% [85.5–98.8] (44/46)** | 94.7% [82.7–98.5] (36/38) | 2.5% [0.4–12.9] (1/40) |
| A rule files only into a contact folder | history ≥ 0.60 | 11.3% [7.7–16.3] (24/212) | 95.8% [79.8–99.3] (23/24) | **8.5% [5.4–13.0] (18/213)** | **94.4% [74.2–99.0] (17/18)** | — | 0.0% [0.0–8.8] (0/40) |
| No rule: the history alone | history ≥ 0.60 | 11.3% [7.7–16.3] (24/212) | 95.8% [79.8–99.3] (23/24) | **8.5% [5.4–13.0] (18/213)** | **94.4% [74.2–99.0] (17/18)** | — | 0.0% [0.0–8.8] (0/40) |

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

| N mails per folder | Correctly sorted (mails with a folder, no threshold) | Filed at the threshold kept (0.60) | Correct among filed |
|---|---|---|---|
| 3 | 7.5% [4.4–12.4] (13/173) | 0.0% [0.0–1.8] (0/213) | — |
| 5 | 12.7% [8.5–18.5] (22/173) | 0.0% [0.0–1.8] (0/213) | — |
| 10 | 19.7% [14.4–26.2] (34/173) | 0.0% [0.0–1.8] (0/213) | — |
| 20 | 27.7% [21.6–34.8] (48/173) | 0.5% [0.1–2.6] (1/213) | 100.0% [20.7–100.0] (1/1) |
| 30 | 29.5% [23.2–36.7] (51/173) | 3.3% [1.6–6.6] (7/213) | 100.0% [64.6–100.0] (7/7) |
| all | 37.6% [30.7–45.0] (65/173) | 8.5% [5.4–13.0] (18/213) | 94.4% [74.2–99.0] (17/18) |

## 7. Success per folder: every answer taken, no threshold (test split)

Share of the mails of each folder that are put back in it, with the 95% interval. With so few mails per folder, only large gaps mean something.

| Folder | Mails | History (nearest neighbors) |
|---|---|---|
| publications | 51 | 47.1% [34.1–60.5] |
| tw_commercial_group | 33 | 24.2% [12.8–41.0] |
| corporate | 26 | 38.5% [22.4–57.5] |
| systems | 22 | 13.6% [4.7–33.3] |
| hea_nesa | 14 | 64.3% [38.8–83.7] |
| articles | 12 | 50.0% [25.4–74.6] |
| enron_t_s | 10 | 20.0% [5.7–51.0] |
| enron_travel_club | 5 | 60.0% [23.1–88.2] |

## 8. Most frequent confusions: every answer taken, no threshold (test split)

**History (nearest neighbors)**

| True folder | Answer | Count |
|---|---|---|
| publications | (no answer) | 26 |
| tw_commercial_group | (no answer) | 25 |
| systems | (no answer) | 19 |
| corporate | (no answer) | 14 |
| articles | (no answer) | 6 |
| enron_t_s | (no answer) | 6 |
| (no folder) | tw_commercial_group | 3 |
| hea_nesa | (no answer) | 3 |
| (no folder) | corporate | 2 |
| enron_travel_club | (no answer) | 2 |

## How to read these results

- **What matters for the product** is the test row of section 2: the share of mails a method can file on its own, and how often it is right when it does. Section 1 has no threshold: it says how good the suggestions are, not what can be automated.
- **When little can be filed automatically**, section 1b takes over: it says how often the user will find the right folder among the few proposed, which is what makes sorting by hand fast.
- A threshold is only worth what the validation split was worth: if the test row falls clearly below the target, the method is not stable enough to file on its own.
- The "(no folder)" mails come from folders the methods were never shown. A method that files them anyway is confidently wrong: this is the error a user forgives least.
- The expected answers are **the owner's own filing**: if it was itself inconsistent (the same type of mail in two folders), no method can reach 100%.
- One mailbox is one case. A result measured on it says nothing certain about another mailbox, another language or another way of filing.
