# Enron, mailbox `lokay-m`

A public dataset: one mailbox of the [Enron corpus](https://www.cs.cmu.edu/~enron/) (version of May 7, 2015),
where each mail keeps the folder its owner had filed it in. English mails, 2000–2002.

| File | Content | Rebuilt with |
|---|---|---|
| `manifest.csv` | the mails used: identifier, path in the corpus, split, SHA-256 | `dataset-enron --user lokay-m --max-per-folder 150 --manifest` |
| `mails.csv` (not versioned) | 1,062 mails: 9 folders + the "(no folder)" class, with their split | `fetch-enron` |
| `folders.csv` | one description per folder, written by the LLM from history mails, not proofread | `prepare --dataset datasets/enron-lokay-m --generate-descriptions` |
| `api_cache.json.gz` | every answer of Jev, the LLM and the embeddings model (embeddings computed from the public corpus: not readable, but part of the meaning can in theory be reconstructed) | `run` (with the keys) |
| `report.md`, `results_detail.csv` (detail not versioned) | the results | `run --dataset datasets/enron-lokay-m --chronological --curve` |

Rebuild the report without any key and without sending any mail (a few seconds):

```bash
cd evals && python3 -m app.main fetch-enron     # once: downloads the public corpus and checks every mail
python3 -m app.main run --dataset datasets/enron-lokay-m --chronological --curve --offline
```

The same command without `--offline`, with the keys, calls the APIs again for anything missing from the cache.
Models: `jev-1.13.0`, `mistral-small-latest`, `mistral-embed`, called on 2026-11-20.

How the dataset was made (see `app/dataset/selection.py`):

- at most 150 mails per folder, spread evenly over the life of the folder;
- "(no folder)" = the folders `kim_s_files` and `personal` (held out, chosen by a hash of their name) and
  `lorraine_s_files` (fewer than 5 mails): 157 mails;
- temporal split: history until 2001-05-11 (637 mails), validation until 2001-10-25 (212), test until 2002-03-25 (213).

Limits to keep in mind when quoting the report:

- one mailbox, in English: it says nothing certain about French mails or another way of filing;
- two folders (`publications`, `enron_travel_club`) do not exist yet in the history: Jev and the LLM only get
  their name, without a description, while the history learns them as their first mails are filed;
- folder names such as `enron_t_s` mean little to a model that has only a one-sentence description.
