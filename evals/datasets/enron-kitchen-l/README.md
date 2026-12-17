# Enron, mailbox `kitchen-l`

A public dataset: one mailbox of the [Enron corpus](https://www.cs.cmu.edu/~enron/) (version of May 7, 2015),
where each mail keeps the folder its owner had filed it in. English mails. Second mailbox of the baseline:
it was added to check whether the conclusions drawn from `enron-lokay-m` hold elsewhere.

| File | Content | Rebuilt with |
|---|---|---|
| `manifest.csv` | the mails used: identifier, path in the corpus, split, SHA-256 | `dataset-enron --user kitchen-l --max-per-folder 150 --manifest` |
| `mails.csv` (not versioned) | 2,818 mails: 35 folders + the "(no folder)" class, with their split | `fetch-enron` |
| `folders.csv` | type and descriptions of each folder (written by the LLM from history mails) | `prepare --dataset datasets/enron-kitchen-l --generate-descriptions` |
| `folders_review.md` (not versioned) | readable copy of `folders.csv`, to proofread | `prepare --dataset datasets/enron-kitchen-l` |
| `api_cache.json.gz` | every answer of Jev, the LLM and the embeddings model (embeddings computed from the public corpus: not readable, but part of the meaning can in theory be reconstructed) | `run` (with the keys) |
| `report.md`, `results_detail.csv` (detail not versioned) | the results | `run --dataset datasets/enron-kitchen-l --chronological --curve` |

Rebuild the report without any key and without sending any mail:

```bash
cd evals && python3 -m app.main fetch-enron     # once: downloads the public corpus and checks every mail
python3 -m app.main run --dataset datasets/enron-kitchen-l --chronological --curve --offline
```

Models: `jev-1.13.0`, `mistral-small-latest`, `mistral-embed`, called on 2026-11-20. The first run sent 8
requests at a time and 62 LLM requests were refused (rate limit); they were sent again, 2 at a time, before
the report was written. No answer is missing from the cache.

How the dataset was made (see `app/dataset/selection.py`):

- at most 150 mails per folder, spread evenly over the life of the folder;
- "(no folder)" = 12 folders held out (chosen by a hash of their name) and 6 folders with fewer than 5 mails: 616 mails;
- temporal split: 1,690 history mails, 564 validation mails, 564 test mails;
- contact folders, declared from the names only, before the first run: `_americas/julie`, `_americas/tammie`.

Limits to keep in mind when quoting the report:

- nine folders (`_americas/netco_*`) only exist in the test period, and `_americas/esvl` has no history: the
  owner reorganised her filing. Jev and the LLM get the name of these folders without a description; the
  history has to learn them as their first mails are filed;
- 11 of the 35 folders have no description for that reason;
- the validation split holds 186 "no folder" mails and the test split 41: the two periods do not look alike,
  so a threshold chosen on the first says less about the second than on `enron-lokay-m`.
