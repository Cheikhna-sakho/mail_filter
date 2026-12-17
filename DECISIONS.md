# Decisions

Choices that shape the results, with the reason and the moment they were made. A decision taken
before seeing a result is worth more than one taken after: the column "Decided" says which is which.
Newest last.

## 1. No figure without a committed report

- **Decided**: 2026-11-20, before the first evaluation.
- **Rule**: a number about sorting quality is only written (README, `spec.md`, comments, an interview
  answer) if a report committed under `evals/datasets/` gives it, with its count and its confidence
  interval. The report must be rebuilt from the repository and the public corpus, without a key:
  `python3 -m app.main fetch-enron`, then `python3 -m app.main run --dataset datasets/<name> --chronological --curve --offline`.
- **Why**: the first version of `spec.md` stated "95 to 98%" and "~97%" from trials whose mails and
  reports were never kept. Nobody, the author included, could check them.
- **Consequence**: the list of the mails used (`manifest.csv`, with their SHA-256) is versioned with every
  API answer (`api_cache.json.gz`). The mails are not: they come from real people, and `fetch-enron` rebuilds
  them from the public source and checks each one. Figures
  on private mails can be quoted only as "measured on my own mailbox, not reproducible by a third party".

## 2. Confidence of the nearest-neighbor vote: a missing voter counts against

- **Decided**: 2026-11-20, before any evaluation was run. It was found by reading the code, not by
  looking at results.
- **Before**: confidence = share of the winning folder among the neighbors that voted. With a single
  neighbor, that share is 1.0: the least evidence gave the highest confidence.
- **Now** (`evals/app/methods/history/method.py`, `vote`): confidence = weight of the winning folder
  divided by (weights of the voters + 1 for each of the 5 seats left empty). An empty seat is a missing
  neighbor, or a neighbor below the similarity floor. One neighbor gives at most 0.2; five close
  neighbors in one folder give about 1.0.
- **Why**: a confidence must go down when there is less evidence, or a threshold on it protects nothing
  at the start of a mailbox, exactly when mistakes are most likely.
- **Cost**: the old and new confidences are not comparable; a threshold tuned on the old one is void.
- **Not verified**: the old definition was never evaluated on the versioned datasets, so there is no
  measured "before / after". The change is justified by the argument above, not by a figure.

## 3. Mails kept per folder: spread over time, not the most recent ones

- **Decided**: 2026-11-20, after seeing the *composition* of the first dataset (mails per folder and
  per split), before any method was run on it.
- **Before**: a folder with more than N mails kept its N most recent ones.
- **Now** (`evals/app/dataset/selection.py`, `spread`): it keeps N mails evenly spaced over its whole life.
- **Why**: with a temporal split, "the most recent N" put a large folder entirely in the test period,
  with no old mail: a 1,159-mail folder looked like a folder created the day before. The evaluation
  would have measured an artifact of the sampling.
- **Limit**: the IMAP builder still downloads only the most recent N mails of each folder, to keep the
  export short. Raise `--max-per-folder` for a private dataset if large folders end up without history.

## 4. Folder types on Enron: by name only

- **Decided**: 2026-11-20, before the first run on `enron-kitchen-l`; after the results of
  `enron-lokay-m` were known.
- **Rule**: a folder is a `contact` folder when it is named after a person, a `topic` folder otherwise.
  `enron-kitchen-l`: `_americas/julie` and `_americas/tammie`. `enron-lokay-m`: none.
- **Why**: in the app the owner declares the type of each folder. Enron has no such declaration, so a
  mechanical criterion was applied from the names alone, without looking at which rules succeed.
- **Limit**: it is one person's reading of folder names. `folders_review.md` shows, for each folder, who
  writes in it; the owner of the project reviews it. Changing a type changes the "contact folders only" row.

## 5. The ways of using the rules were proposed after seeing a test result

- **Decided**: 2026-11-20, after the test results of `enron-lokay-m`.
- **Fact**: the idea of restricting the rules (only when the history agrees; only into contact folders)
  came from reading the test split of `enron-lokay-m`, where the rules pulled the cascade under the target.
- **Consequence**: for these variants, `enron-lokay-m` is no longer a clean test: it is the mailbox that
  suggested them. `enron-kitchen-l` was run once, after the code was committed, and is the cleaner check.
  Settings are still chosen on the validation split of each mailbox.

## 6. In the app, a label validated by the engine does not vote

- **Decided**: 2026-11-20, before the sorting engine of the app was written; no result of the app
  exists yet.
- **Rule**: the history only learns from labels validated by the user, by a sender rule, by the thread,
  or imported from an existing folder (`VOTING_VALIDATIONS` in `backend/app/labels/type.py`). A label
  the engine validated on its own (`validated_by = auto`) is shown on the mail but is not an example:
  it does not vote, and a reply in the same thread does not inherit it.
- **Why**: otherwise one wrong automatic filing becomes a neighbor of the next similar mails and votes
  for itself. The error would spread, with a confidence that grows each time, and nobody looking at it.
- **Cost**: a label in automatic mode stops gaining examples from its own filings; it only learns again
  when the user validates or corrects. Accepted: slower learning rather than self-confirmation.
- **Checked by**: `backend/tests/test_sorting.py` (`test_automatic_validations_do_not_vote`,
  `test_thread_ignores_proposed_rejected_and_automatic_labels`).
- **Not measured**: the evals have no automatic mode over time, so no figure says how much this changes.

## 7. Local embeddings: which models, and how they are compared

- **Decided**: 2026-11-20, before any local model was run on any mail. The results of `mistral-embed`
  on both mailboxes were known.
- **Models**: the multilingual models that `fastembed` 0.9.1 offers and that fit a laptop (1 GB or less,
  CPU only): `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (0.22 GB, reads the first
  128 tokens of a mail), `sentence-transformers/paraphrase-multilingual-mpnet-base-v2` (1.0 GB, 512
  tokens), `minishlab/potion-multilingual-128M` (0.5 GB, static embeddings, 512 tokens).
  `intfloat/multilingual-e5-large` (2.2 GB) is left out for its size.
- **Comparison**: same mails, same splits, same vote, same grid of thresholds and floors as
  `mistral-embed`; only the vectors change (`run --history-only --embed-local MODEL`). Each model gets
  its own report next to the main one. Nothing was tuned for a local model.
- **Reading**: three models are tried, so the best of the three on the test split is partly luck. A
  local model is called "close" to `mistral-embed` only if this holds on both mailboxes, for the first
  suggestion and for the first 3.
- **Limit**: both mailboxes are in English. "Multilingual" is what the models claim, not something
  these reports check.

## 8. Known services and List-Unsubscribe: two sources that only propose

- **Decided**: 2026-11-28, before the pipeline of the app was written. No result exists for either source.
- **What they are**: a table of sender domains of known services (`backend/app/labels/service_domains.csv`,
  versioned by `config.DOMAINS_VERSION`) pointing to the default labels of the welcome screen, and the
  `List-Unsubscribe` header as the sign of a newsletter. Sources `domain_table` and `list_unsubscribe`.
- **Departure from the rule "a sender rule never decides a topic label"**: the table does decide a topic
  label from the sender. It is kept apart from `contact_rules` for that reason, and it is a hand-written
  list of services, not rules learned from the folders (the kind measured in the evals, right 55.6% of
  the time on K, `spec.md`).
- **Rule**: both sources only propose (`PROPOSING_SOURCES` in `backend/app/labels/type.py`): the label
  shows up in "À trier". The engine validates it on its own only for a label in `auto` mode, and then with
  `validated_by = auto`, which does not vote (decision 6). A contact rule written by the user still
  validates directly. So a label of these sources becomes an example only once the user validated it.
- **Why**: nothing measures them. A source that files on its own and feeds the history before anyone
  checked it is what decision 6 forbids.
- **The table is a draft**: written from memory, not checked against real mails. The app does not read
  it until `config.DOMAIN_TABLE_REVIEWED` is set, after the user read the file.
- **Not measured, and not measurable here**: the two Enron mailboxes (2001, English, internal mail) have
  none of these services and no `List-Unsubscribe`. The first figures will come from the `decisions`
  journal of the app, per source.
- **Checked by**: `backend/tests/test_labels.py`, `backend/tests/test_pipeline.py`
  (`test_a_known_service_is_proposed_not_filed`, `test_a_newsletter_is_proposed`,
  `test_a_label_in_auto_mode_is_filed_but_is_not_an_example`).

## 9. The table of services needs an authenticated sender

- **Decided**: 2026-11-28, with decision 8.
- **Problem**: the `From` header is whatever the sender wrote. A phishing mail in the name of a bank would
  get the suggestion "Banque" from the table, which would make it look more legitimate.
- **Rule**: the table only applies when the mail server authenticated the sender's domain: `dmarc=pass`,
  or `dkim=pass` with a signing domain that is the sender's or a parent of it, in the
  `Authentication-Results` header (`sender_authentication` in `shared/mailtext`; stored in
  `mails.sender_auth`). `spf=pass` alone does not count: it is about the envelope, not the `From` the user
  reads. Otherwise the source proposes nothing and the journal says why.
- **Only the topmost header is read**: each server writes its own above the others, so the first one is
  the user's own server's; the ones below travelled with the mail.
- **Limits**:
  - if the user's server writes no `Authentication-Results`, the topmost one may come from the sender:
    hence the trusted server below;
  - alignment is checked without the public suffix list: "the same domain or a parent of it";
  - an authenticated domain is not an honest one: `banque-fr.example` passes DMARC for itself. It is not
    in the table, so it gets no suggestion, but nothing here detects phishing;
  - contact rules do not check authentication: the user wrote them for their own correspondents.
- **Trusted server, confirmed by the user** (added 2026-11-28, same day, before the pipeline): the
  name of the server that wrote the header is stored with each mail (`mails.auth_server`). The app shows,
  in the settings of each mailbox, the name it finds most often, and the user confirms it or types
  another one (`accounts.auth_server`, `PUT /accounts/{id}/auth-server`). The app never confirms by
  itself: a guess taken silently would be one more thing nobody checked. Until a mailbox has a confirmed
  server, the table of services does not apply to it; after, only to mails whose header carries that name.
  - Limit: a header without a server name (some Microsoft headers) can never be trusted this way, so the
    table stays off for such a mailbox. To revisit with the Outlook connector.
  - Limit: the most frequent name is only a suggestion; if most mails of a mailbox were forged, it would
    be wrong. The count is shown next to it so the user can judge.
- **Checked by**: `backend/tests/test_extraction.py` (header signals), `backend/tests/test_api.py`
  (`test_auth_server_is_detected_but_only_trusted_once_confirmed`), `backend/tests/test_pipeline.py`
  (`test_a_spoofed_sender_gets_no_suggestion_and_the_journal_says_why`,
  `test_the_table_waits_for_a_confirmed_server`, `test_a_header_from_another_server_is_not_trusted`).
- **In the journal**: a suggestion held back is a line with `action = withheld` and its `reason`
  (`sender_not_authenticated`, `auth_server_not_confirmed`, `auth_server_mismatch`).

## 10. One mail, several rows: the first one imported is the mail

- **Decided**: 2026-11-28, when the sync stopped deleting mails on a re-import.
- **Fact**: the same message can have several rows in `mails`: present in two mailboxes, copied in two
  folders, or moved on the server (the app then imports it again from its new folder; the old row stays
  if it carries a label or a line of the journal, see `sync/service.py`).
- **Rule**: for the list and for the sorting engine, a mail is one Message-ID, and the row that counts is
  the one with the smallest id (`unique_mail_ids` in `backend/app/mails/service.py`). It is the first
  one imported, so the one the user's labels are on.
- **Limits**:
  - a mail without a Message-ID cannot be merged: moved during a re-import, it shows twice;
  - the row shown keeps the folder and the mailbox of the first import, not where the mail is now;
  - a re-import only matches mails inside one folder: a mail moved to another folder is a new row,
    merged at display time, not at import time;
  - two different mails with the same Message-ID (a broken sender) are shown as one.
- **Checked by**: `backend/tests/test_api.py` (`test_a_mail_moved_during_a_reimport_is_shown_once`,
  `test_date_view_two_mailboxes_without_duplicate`).
