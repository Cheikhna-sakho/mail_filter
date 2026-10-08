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

## Structure

```
evals/
├── example/sample_mails.csv   60 fictional mails to try the evals
└── app/
    ├── main.py                entry point: one command per step
    ├── config.py              every setting: constants, environment (keys, models, prices), command line
    ├── dataset/               building and reading the dataset (mails.csv, folders.csv)
    │   ├── imap/              from a real mailbox, read-only
    │   └── enron/             from the Enron corpus
    ├── prepare/               folders.csv: the folders and their descriptions
    ├── methods/               one folder per sorting method, each with its code and a short doc
    │   ├── rules/             rules.md
    │   ├── jev/               jev.md
    │   ├── llm/               llm.md
    │   └── history/           history.md (embeddings + nearest neighbors)
    ├── evaluation/            choosing the mails to test, running the methods, metrics
    ├── report/                report.md (one function per section) and results_detail.csv
    └── api/                   HTTP client with retries, cache of the answers, LLM call
```

Every command is run from this `evals/` folder: `python3 -m app.main <command>`.
`python3 -m app.main <command> --help` lists the options of a command.

---

## 1. Build the dataset from your already-filed mails

```bash
# See the available folders
python3 -m app.main dataset-imap --server imap.gmail.com --user you@gmail.com --list

# Export (40 most recent mails per folder, by default)
python3 -m app.main dataset-imap --server imap.gmail.com --user you@gmail.com
```

- **Gmail**: you need an *app password*, not your usual password. It requires two-step verification to be enabled. You create it in Google Account → Security → App passwords. IMAP access must also be enabled in the Gmail settings.
- **Orange** `imap.orange.fr` · **Free** `imap.free.fr` · **SFR** `imap.sfr.fr` · **OVH** `ssl0.ovh.net` · **La Poste** `imap.laposte.net`
- **Outlook / Hotmail**: Microsoft blocks IMAP access by password. For now, test with another mailbox.
- Folders are opened **read-only**: nothing is modified.
- You can choose the folders: `--folders "Invoices,Bank,Client Dupont"`.
- The password is prompted for, or read from the `IMAP_PASSWORD` environment variable.
- A mail filed in several folders (common with Gmail labels) is discarded, because it has no single answer.

**Goal: about 200 mails, spread over at least 5 folders.** No sorted folders? You can fill in `mails.csv` by hand (columns `folder`, `subject`, `sender_address`, `excerpt`). You can also try the evals with the 60 fictional mails of `example/sample_mails.csv`.

The full column list of `mails.csv` is: `message_id`, `folder`, `date`, `sender_name`, `sender_address`, `subject`, `excerpt`.

A public alternative is the Enron corpus, where each mail keeps the folder its owner had filed it in:

```bash
python3 -m app.main dataset-enron --maildir ~/data/maildir --user lokay-m
```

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

## 3. Describe the folders

```bash
python3 -m app.main prepare --mails mails.csv --generate-descriptions
```

This command creates `folders.csv` (columns `folder`, `mail_count`, `description_fr`, `description_en`). The LLM writes one sentence of description per folder in it, in French and in English. **Proofread it and fix it if needed**, because a good description improves the sorting a lot.

The mails used to write the descriptions are then **excluded from the test** (they are listed in `description_sample.txt`), so as not to skew the result.

Without an LLM key, run `prepare` without `--generate-descriptions`, then fill in the descriptions by hand.

## 4. Run the evals

```bash
python3 -m app.main run --mails mails.csv --limit 30   # quick trial
python3 -m app.main run --mails mails.csv              # full test
```

Useful options:

- `--chronological`: rules and history only see the mails older than the tested one, as in real life;
- `--curve`: how many filed mails per folder the history needs to become reliable;
- `--no-llm`: do not call the LLM for classification.

Cost of a full test on 200 mails: **less than one cent** for Jev, and a few cents for the LLM. Responses are kept in `api_cache.json`: re-running the evals costs nothing.

## 5. Read the results

- `report.md`: the summary.
  - Table 1: accuracy and cost of each method, including the score **on the mails that no rule covers**. That is where a model is really useful.
  - Table 2: **the key figure**. For each confidence threshold, the share of mails that Jev files on its own, and its accuracy on those mails.
  - Table 3: the cascade with the LLM, compared with the LLM alone.
  - Table 3 bis: the cascade without LLM (rules → history → Jev), and the calibration of the history.
  - Table 3 ter (`--curve`): the learning curve of the history.
  - Tables 4 and 5: the score per folder, and the folders that Jev confuses.
- `results_detail.csv`: every mail, with the prediction of each method. Open it in a spreadsheet to see the errors.

**How to decide:**

- A method exceeds **95%** accuracy while filing at least 60% of the mails: it does the job in French.
- EN criteria clearly beat FR criteria: in the app, keep the folder descriptions in English.
- The cascade reaches the accuracy of the LLM alone for a fraction of its cost: the rules → Jev → LLM architecture is validated.

## Privacy

Everything stays on your computer, except the sender, the subject and the first 1,500 characters of each tested mail. This text is sent to TypeSafe (Jev) and to the LLM provider. `mails.csv` and `api_cache.json` contain your mails: do not share them, and delete them once the test is done.
