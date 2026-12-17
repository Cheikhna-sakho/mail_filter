# Evals: which method files French mails correctly, and at what cost?

Before putting a sorting method in the app, it is measured here on mails whose right folder is known.

The "right answers" are **your own filing**: the mails you have already sorted into your folders or labels.
Each method has to put them back in the same folder.

Methods compared:

1. **Rules**: an already-known sender goes to its usual folder. No AI, free.
2. **Jev** with folder descriptions in French, then in English (the mail itself stays in French).
3. **A multilingual LLM** (Mistral by default), used as the reference.
4. **History**: the closest already-filed mails (embeddings) vote for their folder.

And two **cascades**, cheapest method first:

- rules → Jev → the LLM only when Jev hesitates;
- rules → history → Jev → otherwise the mail stays "to sort" (no LLM).

All you need is Python 3.8 or later. There is nothing to install.

Three rules make the figures defensible:

1. **A temporal split.** The oldest mails are the *history* (what the owner had already filed; never
   tested), the next ones the *validation* split, the most recent ones the *test* split. With
   `--chronological`, a method only ever sees mails older than the one it sorts.
2. **A "no folder" class.** Some mails come from folders the methods are never shown (folders too
   small to be learned, and about one folder in five held out on purpose). The right answer for them is
   to leave the mail "to sort": this measures whether a method knows when it does not know.
3. **Thresholds chosen on validation, verified on test.** A confidence threshold is a setting. It is
   chosen on the validation split, then applied once to the test split; every rate comes with its
   count and its 95% confidence interval (Wilson).

## Structure

```
evals/
├── datasets/                  PUBLIC datasets, versioned: mails, descriptions, API answers, report
├── example/sample_mails.csv   60 fictional mails to try the evals
├── private/                   your real mails (ignored by git, created by dataset-imap)
├── tests/                     unit tests, no network
└── app/
    ├── main.py                entry point: one command per step
    ├── config.py              every setting: split, thresholds, environment (keys, models, prices), command line
    ├── privacy.py             what may be sent to an API, and the pseudonyms of --anonymize
    ├── dataset/               building and reading the dataset (mails.csv, folders.csv)
    │   ├── selection.py       temporal split, "no folder" class
    │   ├── imap/              from a real mailbox, read-only
    │   └── enron/             from the Enron corpus
    ├── prepare/               folders.csv: the folders and their descriptions
    ├── methods/               one folder per sorting method, each with its code and a short doc
    │   ├── rules/             rules.md
    │   ├── jev/               jev.md
    │   ├── llm/               llm.md
    │   └── history/           history.md (embeddings + nearest neighbors)
    ├── evaluation/            running the methods, metrics (Wilson), choice of the thresholds
    ├── report/                report.md (one function per section) and results_detail.csv
    └── api/                   HTTP client with retries, cache of the answers
```

Every command is run from this `evals/` folder: `python3 -m app.main <command>`.
`python3 -m app.main <command> --help` lists the options of a command.
The text of a mail (excerpt, text shown to the models) comes from `shared/mailtext`, the function the
app itself uses.

Tests: `python3 -m unittest discover -s tests -t .`

---

## The public baseline: Enron

Two mailboxes of the public Enron corpus (English mails), in chronological mode. The folder descriptions,
every API answer and the reports are versioned. **The mails are not**: they are real mails from real people.
`manifest.csv` lists the exact mails used for each mailbox, with the SHA-256 of each one.

| | Mails | Folders | Test mails | Report |
|---|---|---|---|---|
| **L** [`datasets/enron-lokay-m/`](datasets/enron-lokay-m/) | 1,062 | 9 | 213 (40 "no folder") | [report](datasets/enron-lokay-m/report.md) |
| **K** [`datasets/enron-kitchen-l/`](datasets/enron-kitchen-l/) | 2,818 | 35 | 564 (41 "no folder") | [report](datasets/enron-kitchen-l/report.md) |

Each report is rebuilt without a key. `fetch-enron` downloads the corpus from its public source (443 MB),
checks its SHA-256, rebuilds the mails and compares each one with the manifest; it fails if one is missing
or differs:

```bash
python3 -m app.main fetch-enron     # once; --archive FILE or --url MIRROR if the source is unavailable
python3 -m app.main run --dataset datasets/enron-lokay-m --chronological --curve --offline
python3 -m app.main run --dataset datasets/enron-kitchen-l --chronological --curve --offline
```

Figures of those reports, on the test split, with the 95% Wilson interval:

| | L: correct, every answer taken | L: filing alone at the threshold chosen on validation | K: correct, every answer taken | K: filing alone |
|---|---|---|---|---|
| History (nearest neighbors) | 80.9% [74.4–86.1] | files 38.0% of the mails, 96.3% [89.7–98.7] correct (78/81) | 49.1% [44.9–53.4] | no threshold reaches 95% on validation |
| Jev | 57.8% [50.4–64.9] | no threshold reaches 95% | 30.2% [26.4–34.3] | no threshold reaches 95% |
| LLM (`mistral-small-latest`) | 45.1% [37.9–52.5] | no threshold reaches 95% | 18.2% [15.1–21.7] (95/523, 16 without an answer) | no threshold reaches 95% |
| Sender rules, on the mails they cover | 95.8% [88.3–98.6] (68/71) | — | 55.6% [39.6–70.5] (20/36) | — |

**No answer = failure.** These scores cover the test mails that have a folder (173 on L, 523 on K), and a mail
left without an answer counts as a failure. Only the LLM on K is concerned: it left 16 mails unanswered, hence
95/523. Section 1 of the report gives 18.7% (95/507) because it only counts the mails that got an answer.

The cascade rules → history, four ways of using the rules (section 4 of each report; filed, then correct among filed):

| Use of the rules | L | K |
|---|---|---|
| A rule files as soon as it applies | 52.1% filed, 90.1% [83.1–94.4] correct; target missed on validation | 6.4% filed, 55.6% [39.6–70.5] correct; target missed on validation |
| Only if the history proposes the same folder | 47.4% filed, 93.1% [86.4–96.6] correct | 0.2% filed (1 mail, wrong) |
| Only into a contact folder | no contact folder: same as the history alone | 0 mail filed; target missed on validation |
| No rule: the history alone | 38.0% filed, 96.3% [89.7–98.7] correct | 0 mail filed; target missed on validation |

When a mail stays "to sort", is the right folder among the first 3 proposed? (section 1b; test mails that
have a folder, a mail without any suggestion counted as a miss)

| | L: first suggestion right | L: right among the first 3 | K: first suggestion right | K: right among the first 3 |
|---|---|---|---|---|
| History (nearest neighbors) | 80.9% [74.4–86.1] | **92.5% [87.6–95.6]** (160/173) | 49.1% [44.9–53.4] | **69.4% [65.3–73.2]** (363/523) |
| Jev (criteria language kept on validation: English on L, French on K) | 57.8% [50.4–64.9] | 74.0% [67.0–80.0] | 29.8% [26.1–33.9] | 46.7% [42.4–50.9] |
| LLM, asked for its 3 folders in a second question | 43.9% [36.7–51.4] | 77.5% [70.7–83.0] | 18.4% [15.3–21.9] | 25.0% [21.5–28.9] |
| Sender rules (one folder at most) | 39.3% [32.3–46.7] | 39.3% [32.3–46.7] | 3.8% [2.5–5.8] | 3.8% [2.5–5.8] |

History gets there while proposing fewer folders: 1.7 per mail on L and 2.5 on K, against 3 for Jev and the LLM.

### Synthesis of the two mailboxes

**What holds on both**

- **The order of the methods**: history, then Jev, then the LLM, whether one looks at the first answer or at
  the first 3. The intervals of history and Jev do not overlap on either mailbox.
- **The overconfidence of Jev and the LLM.** At a stated confidence of 0.9 or more, Jev is right 64.5% (L) and
  41.3% (K) of the time, the LLM 36.8% and 17.7% (section 3). On neither mailbox does a threshold let them
  file at 95% (section 2).
- **Sender rules are the weak stage**: right 95.8% [88.3–98.6] of the time on the mails they cover on L,
  55.6% [39.6–70.5] on K, and nothing holds them back when they are wrong (section 4).

**What does not hold**

- **The share of mails filed automatically depends on the mailbox.** On L the history files 38.0% of the
  mails on its own, 96.3% [89.7–98.7] correct. On K no threshold reaches 95% on validation and nothing is
  filed; at a confidence of 0.9 or more the history is right 75.4% [62.9–84.8] of the time there. So no
  threshold and no automation rate can be promised in advance for a new mailbox: it has to be measured on it.
- **What the product can count on instead is the suggestion.** Even on K, where nothing can be automated,
  the right folder is among the 3 proposed by the history for 69.4% of the mails, with 35 folders to choose from.

**Limits**

- **Two mailboxes, both in English, both from the same company.** Nothing here says how the methods
  behave on French mails or on a personal mailbox: that is what the private dataset is for.
- **Small numbers.** 213 and 564 test mails; the automatic filing on L rests on 81 filed mails, so "96.3%"
  may be 89.7% in real life. Per-folder figures (section 7) only show large gaps.
- **K is harder for a reason that is also a limit of the method**: 35 folders, nine of which only appear in
  the test period. The history cannot propose a folder it has no example of; such mails count as misses.
- **The comparison is not on equal terms.** Jev and the LLM only know a folder by a one-sentence description
  written by an LLM and not proofread yet (`folders_review.md`), and by its name alone when the folder was
  created after the history. Better descriptions could move their figures; they would have to be run again.
- **The rule variants were proposed after reading the test result of L**, so L is not a clean test for them;
  restricting the rules to contact folders could not be tested, these mailboxes having almost none
  (`DECISIONS.md`, 4 and 5).
- **The expected answer is the owner's own filing**, with its inconsistencies, and a mail filed in several
  folders was discarded. The "no folder" class is simulated by hiding folders, not observed.
- **One embeddings model** (`mistral-embed`), one k (5), one LLM (`mistral-small-latest`), one Jev version:
  none of these was tuned, and the LLM top-3 comes from a second prompt, not from the one behind its other figures.

### History with a local embeddings model

Same mails, same splits, same vote: only the vectors change, computed on the computer instead of by
`mistral-embed` (`--history-only --embed-local MODEL`, three multilingual models chosen before any run:
`DECISIONS.md`, 7). Each has its report next to the main one (`report_local_minilm.md`,
`report_local_mpnet.md`, `report_local_potion.md`), rebuilt offline like the others, without the model:

```bash
python3 -m app.main run --dataset datasets/enron-lokay-m --chronological --curve --history-only --offline \
  --embed-local sentence-transformers/paraphrase-multilingual-mpnet-base-v2 \
  --report datasets/enron-lokay-m/report_local_mpnet.md --detail datasets/enron-lokay-m/results_detail_local_mpnet.csv
```

Test mails that have a folder, every neighbor voting (section 1b, row "no similarity floor" for the local
models), then what the history files on its own at the settings chosen on validation (section 2):

| Embeddings | L: first suggestion | L: among the first 3 | L: filed alone, correct among filed | K: first suggestion | K: among the first 3 |
|---|---|---|---|---|---|
| `mistral-embed` (API) | 80.9% [74.4–86.1] | 92.5% [87.6–95.6] | 38.0% filed, 96.3% [89.7–98.7] (78/81) | 49.1% [44.9–53.4] | 69.4% [65.3–73.2] |
| MiniLM-L12 multilingual (0.22 GB) | 67.1% [59.7–73.6] | 86.1% [80.2–90.5] | 8.5% filed, 94.4% [74.2–99.0] (17/18) | 37.1% [33.1–41.3] | 55.8% [51.5–60.0] |
| mpnet-base multilingual (1.0 GB) | 68.2% [60.9–74.7] | 89.0% [83.5–92.9] | 11.3% filed, 91.7% [74.2–97.7] (22/24) | 32.5% [28.6–36.6] | 53.5% [49.3–57.8] |
| potion multilingual (0.5 GB, static) | 67.1% [59.7–73.6] | 88.4% [82.8–92.4] | 8.5% filed, 100.0% [82.4–100.0] (18/18) | 40.2% [36.0–44.4] | 58.7% [54.4–62.8] |

- **No local model is close to `mistral-embed`** by the rule set in advance (both mailboxes, first suggestion
  and first 3). The first suggestion is 13 to 14 points lower on L and 9 to 17 points lower on K, and on K
  the intervals do not overlap for any of the three. Only the top 3 on L comes near (86% to 89% against 92.5%).
- **Automatic filing shrinks most**: on L a local model files about one mail in ten on its own, against
  almost four in ten, and on 18 to 24 filed mails the precision is not established. On K nothing is filed
  with any of the four.
- **The three local models cannot be ranked**: their intervals overlap everywhere, and the best one changes
  with the mailbox. The static model (potion) does as well as the two transformers at about 1 ms per mail.
- **What it means for the app**: a local model keeps the mails on the computer and still puts the right
  folder in the first 3 for 86% to 89% of the mails on L and 54% to 59% on K. That is a privacy choice with
  a measured cost, not an equivalent default.
- In these reports the first History row of sections 1 and 1b uses the similarity floor chosen for filing
  (0.70 or 0.90), which leaves most mails without an answer; the row without a floor is the one to compare.
- Limits: English mailboxes only, so "multilingual" is not tested; MiniLM only reads the first 128 tokens
  of a mail; nothing was tuned for the local models (same k, same grid).

## 1. Build a dataset

### From the Enron corpus (public)

```bash
# ≈ 420 MB, 1.7 GB once extracted
curl -LO https://www.cs.cmu.edu/~enron/enron_mail_20150507.tar.gz && tar xzf enron_mail_20150507.tar.gz
python3 -m app.main dataset-enron --maildir maildir --user lokay-m --max-per-folder 150
```

For the two mailboxes of the baseline, `python3 -m app.main fetch-enron` does all of this and checks the result.

The dataset is written to `datasets/enron-<user>/mails.csv`, ignored by git. `--manifest` also writes the list
of the mails used. Each mail keeps the folder its owner had
filed it in.

### From your own mailbox (private)

```bash
# See the available folders
python3 -m app.main dataset-imap --server imap.gmail.com --user you@gmail.com --list

# Export (40 most recent mails per folder, by default) to private/mails.csv
python3 -m app.main dataset-imap --server imap.gmail.com --user you@gmail.com
```

- **Gmail**: you need an *app password*, not your usual password. It requires two-step verification to be enabled. You create it in Google Account → Security → App passwords. IMAP access must also be enabled in the Gmail settings.
- **Orange** `imap.orange.fr` · **Free** `imap.free.fr` · **SFR** `imap.sfr.fr` · **OVH** `ssl0.ovh.net` · **La Poste** `imap.laposte.net`
- **Outlook / Hotmail**: Microsoft blocks IMAP access by password. For now, test with another mailbox.
- Folders are opened **read-only**: nothing is modified.
- You can choose the folders: `--folders "Invoices,Bank,Client Dupont"`.
- The password is prompted for, or read from the `IMAP_PASSWORD` environment variable.

### What both builders do

- A mail filed in several folders (common with Gmail labels) is discarded, because it has no single answer; so is a mail without a date.
- Each folder keeps at most `--max-per-folder` mails. Enron: spread evenly over the whole life of the folder, so that a large folder keeps old mails. IMAP: only the most recent ones are downloaded, so a large folder may have little or no history; raise the limit if that happens.
- Folders with fewer than `--min-per-folder` mails, and about one folder in five (chosen by a hash of its name, so always the same ones), become the **"no folder" class**; their real folder stays in the `original_folder` column.
- The `split` column is set from the dates: 60% oldest → `history`, next 20% → `validation`, last 20% → `test` (`SPLIT_SHARES` in `app/config.py`). The two cut-off dates are the same for every folder.

Columns of `mails.csv`: `message_id`, `folder`, `original_folder`, `split`, `date` (UTC), `sender_name`, `sender_address`, `subject`, `excerpt`. A hand-written file only needs `folder`, `subject`, and ideally `date`, `sender_address`, `excerpt`: the split is then computed when the file is read. You can try the evals with the 60 fictional mails of `example/sample_mails.csv`.

**Goal: a few hundred mails, over at least 5 folders.** With fewer than about a hundred test mails, the confidence intervals are too wide to conclude anything.

## 2. Configure the keys

```bash
export TYPESAFE_API_KEY="your-typesafe-key"    # https://typesafe.ai (Jev)
export LLM_API_KEY="your-mistral-key"          # https://console.mistral.ai (LLM and history)
# Optional: another OpenAI-compatible LLM
# export LLM_BASE_URL="https://api.openai.com/v1"  LLM_MODEL="gpt-..."
# For an exact cost: LLM price in $ per million tokens
# export LLM_INPUT_PRICE=0.1 LLM_OUTPUT_PRICE=0.3
```

A method whose key is missing is skipped. The full list of variables is at the top of `app/config.py`.
The keys of the root `.env` are not read automatically: `set -a; . ../.env; set +a`.

## 3. Describe the folders

```bash
python3 -m app.main prepare --dataset datasets/enron-lokay-m --generate-descriptions
```

This command creates `folders.csv` (columns `folder`, `type`, `mail_count`, `description_fr`, `description_en`)
and `folders_review.md`, a readable copy to proofread (descriptions, type, who writes in each folder). The LLM writes one sentence of description per folder in it, in French and in English. **Proofread it and fix it if needed**, because a good description improves the sorting a lot.

A description is written from the oldest mails of the folder, taken **in the history split only**: no validation or test mail ever helps to write it.

The `type` column is yours to fill: `contact` when the folder is decided by *who* writes, `topic` (the default)
when it is decided by *what* the mail is about. It is never overwritten. The report uses it to test sender
rules that only file into contact folders.

Without an LLM key, run `prepare` without `--generate-descriptions`, then fill in the descriptions by hand.
Running `prepare` again without the option keeps your descriptions and refreshes `folders_review.md`.

## 4. Run the evals

```bash
python3 -m app.main run --dataset datasets/enron-lokay-m --chronological --limit 30   # quick trial
python3 -m app.main run --dataset datasets/enron-lokay-m --chronological --curve      # full test
```

`--dataset DIR` reads and writes every file in that folder (`mails.csv`, `folders.csv`,
`api_cache.json.gz`, `report.md`, `results_detail.csv`). Without it, the files are those of the current
folder, or the ones given with `--mails`, `--folders`, `--cache`, `--report`, `--detail`.

Useful options:

- `--chronological`: rules and history only see the mails older than the tested one, as in real life. **Always use it for a figure you intend to quote**; without it the report says "leave-one-out" and is optimistic;
- `--target-precision 0.95`: the share of correct mails wanted among the mails filed automatically. Each threshold is chosen on the validation split to reach it;
- `--curve`: how many filed mails per folder the history needs to become reliable;
- `--no-llm`: do not call the LLM for classification;
- `--history-only`: only the rules and the history. Neither Jev nor the LLM is called: the only thing sent is the text of the mails to the embeddings model, and `folders.csv` needs no description;
- `--embed-local MODEL`: the history computes its embeddings on this computer with a `fastembed` model, so the text of the mails goes nowhere; with `--history-only`, the run sends nothing at all and needs neither a key nor `--anonymize`. Optional dependency, kept out of the evals: `python3 -m venv .venv-local && .venv-local/bin/pip install -r requirements-local.txt`, then run with `.venv-local/bin/python -m app.main …`. The model is downloaded once from Hugging Face;
- `--offline`: send nothing, only use the answers already in the cache (no key needed).

Cost of a full test on a few hundred mails: a few cents in all. Responses are kept in the cache: re-running the evals costs nothing.

## 5. Read the results

- `report.md`: the summary.
  - Section 1: accuracy and cost of each method when every answer is taken, including the score **on the mails that no rule covers**. This says how good the suggestions are.
  - Section 1b: is the right folder among the first 3 a method proposes? This is what the "to sort" screen relies on when little can be filed automatically.
  - Section 2: **the key table**. For each method, the threshold chosen on validation, then on the test split the share of mails it files on its own, how often it is right, and how many "no folder" mails it files anyway.
  - Section 3: calibration. When a method says 0.9, is it right 9 times out of 10?
  - Section 4: the cascade without LLM (rules → history → "to sort"), with four ways of using the rules: always, only when the history proposes the same folder, only into contact folders, never. Each has its settings chosen on validation.
  - Section 5: the cascade with the LLM, against the LLM alone.
  - Section 6 (`--curve`): the learning curve of the history.
  - Sections 7 and 8: the score per folder, and the folders that get confused.
- `results_detail.csv`: every tested mail, with the prediction of each method. Open it in a spreadsheet to see the errors.

Every rate is written `93.2% [89.1–95.9] (191/205)`: the rate, its 95% Wilson interval, the counts.
**How to decide:** a method can file on its own if, on the **test** split, the lower end of the interval
of "correct among filed" is still acceptable to you, and if it leaves the "no folder" mails alone.

## Privacy

- **Public or fictional datasets** (`datasets/`, `example/`) are sent as they are: sender, subject and the first 1,500 characters of each mail go to TypeSafe (Jev) and to the LLM / embeddings provider.
- **Any other dataset is made of real mails: nothing is sent.** The API methods are skipped, unless you add `--anonymize`: sender names and addresses become stable pseudonyms (`Contact 12 <contact12@domaine3.example>`: the same sender keeps the same pseudonym, so rules and history still work), and addresses, links, phone numbers and long numbers are removed from the subjects and bodies, as well as every sender name of the dataset. Add your own name and others with `--extra-names "First,Last"`.
- To send as little as possible, add `--history-only` to `run` and do not use `--generate-descriptions`: the pseudonymized mails then only go to the embeddings model (Mistral), nothing goes to TypeSafe or to the LLM.
- `--anonymize` is a best effort, not a guarantee: a person named only inside a body, who never wrote to the mailbox, is not known to the tool and stays in the text. Read a few pseudonymized mails before sending anything: `python3 -m app.main show --dataset private --anonymize --count 10` prints them exactly as an API would receive them, and sends nothing.
- Everything derived from real mails (`mails.csv`, the cache, the report, the detail) is written under `private/` and ignored by git, wherever it is under `evals/`. Do not share these files, and delete them once the test is done.
- **The cache contains embeddings computed from the public Enron corpus.** They are not readable, but part of the
  meaning can in theory be reconstructed.
- Nothing in this repository documents how TypeSafe or Mistral store and use what they receive: read their terms before sending real mails, even pseudonymized.
