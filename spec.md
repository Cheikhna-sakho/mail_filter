# Specification — V0 of the mail sorting app

## Goal of V0

A **local** app, on its author's computer, that:

1. connects to several mailboxes (IMAP, Gmail, Outlook) **in read-only mode**;
2. shows every mail in a unified view;
3. puts a **contact label** and a **topic label** on each mail, learning from the user's validations;
4. **measures its own reliability** on real French mails. This is the question the previous tests could not settle.

Out of V0: writing to the mailboxes (moving, labelling), multiple users, server hosting, sending mails.

## What the tests taught us (to be respected)

- The best sorting engine is **history**: the 5 closest past mails (embeddings) vote. Its confidence is reliable: at ≥ 0.9, it was right in 95 to 98% of cases on the tested mailboxes.
- **Sender rules** (address, then domain) cover about half of the mails, with ~97% success.
- **Jev** and the LLM turned out to be overconfident when they are wrong: not in the V0 engine.
- It takes **10 to 20 validated mails per label** for history to become reliable: hence a suggestion mode at the start.
- A **contact** folder is decided by *who* writes, a **topic** folder by *what* the mail is about. A mail can carry both.

## Architecture

```
frontend/   Next.js (App Router, TypeScript)   → http://localhost:3000
backend/    Python 3.11+, FastAPI              → http://localhost:8000
            SQLite (one file, data/app.db)
            Embeddings: Mistral API (mistral-embed), the only network call besides mailboxes
```

- The frontend only talks to the backend (JSON REST API). The backend talks to the mailboxes and to Mistral.
- Secrets (IMAP passwords, OAuth tokens, Mistral key): in the system keychain through the `keyring` library, **never** in SQLite or in the repository. The Mistral key may come from `.env` in development.
- Sync: a background task in the backend, every 5 minutes, plus a "Synchroniser" button.
- Planned backend dependencies: `fastapi`, `uvicorn`, `sqlmodel`, `imapclient`, `google-api-python-client`, `google-auth-oauthlib`, `msal`, `httpx`, `numpy`, `keyring`, `python-dotenv`, `pytest`. Frontend: Next.js and what it installs by default, `axios` (HTTP client) and `zod` (schemas, validation); Tailwind accepted.

### Proposed tree

```
backend/app/
  main.py               # uvicorn entry point
  application.py        # builds the FastAPI app, sync task
  config.py             # tunable settings
  database/             # SQLite engine, sessions, simple migrations
  accounts/             # router.py, model.py, type.py
  mails/                # router.py, model.py, type.py
    extraction.py       # headers, excerpt text (reuse message_text from evals/)
  sync/                 # router.py, service.py
  connectors/
    base.py             # common interface: list_folders(), new_mails(since)
    type.py             # RawMail, Batch, ConnectorError
    imap/               # imapclient (read-only client.py, connector.py)
    gmail/              # Gmail API (google-api-python-client)
    outlook/            # Microsoft Graph (msal + httpx)
  keychain/             # secrets (keyring)
  embeddings/           # Mistral call in batches of 32, cache by text hash
  sorting/
    thread.py           # step 1: discussion thread
    rules.py            # step 2: address / domain → contact
    history.py          # step 3: nearest neighbours
    pipeline.py         # chains the steps, writes the suggestions
backend/tests/          # pytest, no network (connectors and Mistral mocked)
frontend/src/
  app/                  # pages (see Screens), they render a template
  templates/            # screens by domain, with their components/ and hooks
  api/                  # <domain>.api.ts + types/
  config/ constants/ utils/ layouts/
```

## Data model (SQLite)

| Table | Main fields |
|---|---|
| `accounts` | id, type (`imap`/`gmail`/`outlook`), address, name, config (JSON: server, port…), status, last_sync, sync cursor (UIDVALIDITY + last UID, Gmail historyId, Graph deltaLink) |
| `mails` | id, account_id, provider_id, message_id, in_reply_to, references, date, sender_name, sender_address, recipients, subject, excerpt (1,500 characters max), source_folder (IMAP folder or Gmail/Outlook labels) |
| `embeddings` | mail_id, model, vector (float32 BLOB), text hash |
| `labels` | id, type (`contact`/`topic`), name, mode (`suggestion`/`auto`), created_at |
| `contact_rules` | label_id, kind (`address`/`domain`), value |
| `mail_labels` | mail_id, label_id, source (`thread`/`rule`/`history`/`user`), confidence, status (`proposed`/`validated`/`rejected`), date |

Uniqueness: (account_id, provider_id) in `mails`. Duplicates across mailboxes (same `message_id`) are shown only once.

## Connectors (read-only, technically enforced)

| Mailbox | Method | Read-only guaranteed by |
|---|---|---|
| Orange, Free, OVH, La Poste… | IMAP (`imapclient`) | `select_folder(readonly=True)`, `BODY.PEEK[]` only |
| Gmail | Gmail API, OAuth, Google app in "testing" mode (no audit as long as ≤ 100 test users) | `gmail.readonly` scope |
| Outlook / Hotmail / Microsoft 365 | Microsoft Graph, OAuth through `msal` (`common` authority) | `Mail.Read` + `offline_access` scope |

- **Initial import**: the last 6 months (configurable), inbox and user folders, excluding Sent, Trash, Spam, Drafts.
- **Incremental**: IMAP by UID > last UID (re-import everything if UIDVALIDITY changes); Gmail through `history.list`; Graph through a delta query.
- Gmail in testing mode: the authorisation expires after 7 days. The app must detect it and show "Reconnecter Gmail", without crashing.
- Existing folders and labels are kept in `source_folder`: they are used by the welcome screen (see Screens).

## Sorting engine (for each new mail, in order)

1. **Thread**: if `in_reply_to` or `references` points to a mail that is already labelled and validated, copy its labels (confidence 1).
2. **Contact**: sender address in `contact_rules`, otherwise its domain (except consumer webmails: gmail.com, orange.fr, free.fr, hotmail.*, outlook.*, yahoo.*, laposte.net, icloud.com…).
3. **History**: embedding of the text `De : … / Objet : … / excerpt`, cosine similarity with the **older** mails that have a validated label of the same type. The 5 closest vote, weighted by similarity. Confidence = share of the winning vote. Do it separately for the topic label and, if no rule found a contact, for the contact label.
4. **Decision** for each candidate label:
   - label in `auto` mode and confidence ≥ 0.9 → status `validated`;
   - otherwise → status `proposed` (the mail shows up in "À trier" with the suggestion).
5. No candidate → the mail goes to "À trier" without a suggestion.

**Switching to `auto` mode**, label by label: at least 10 validated mails **and** at least 95% of suggestions accepted over the last 20 suggestions of that label. Switch back to `suggestion` if that rate falls below 90%.

**Learning**: each validation or correction by the user creates a row with `source = user`. When the user files a mail from an unknown address under a contact, offer "Toujours ranger les mails de cette adresse ici ?" (then the domain, if it is not a webmail).

Size: a few thousand mails, so a brute-force search with numpy is enough. No vector database in V0.

## Screens (follow the mock-up)

| Route | Content |
|---|---|
| `/welcome` | Add a mailbox (IMAP: server, port, address, password; Gmail and Outlook: OAuth sign-in button). Then suggest labels: existing folders and labels (for each one the user picks contact, topic or ignore), and the 10 most frequent correspondents as contacts. Validating imports their mails as validated examples. |
| `/` | Explorer with 3 views: by contact (tiles: name, number of mails, last subject, related topics), by topic (same), by date (list). Text search. |
| `/to-sort` | Mails that are proposed or have no suggestion. Buttons: validate the suggestion, another label…, ignore. Progress bar per label ("7 validations sur 10 avant le rangement automatique"). |
| `/contacts/[id]` | A contact's folder: addresses and domain that define it (editable), filters by topic, list of mails. |
| `/topics/[id]` | Same for a topic, filters by contact. |
| `/reliability` | **The key measure**: per label and overall, rate of accepted suggestions, at each confidence threshold, and per source (thread, rule, history). This is the test on French mails. |
| `/settings` | Connected mailboxes (status, last sync, reconnect, remove), Mistral key, import period. |

Interface in French; code, routes and data in English. Reading a mail: show the stored excerpt and an "Ouvrir dans Gmail / Outlook" link when possible. No full mail reader in V0.

## API (backend)

```
GET  /accounts                 POST /accounts/imap           DELETE /accounts/{id}
GET  /auth/google/start        GET  /auth/google/callback
GET  /auth/microsoft/start     GET  /auth/microsoft/callback
POST /sync                     GET  /sync/status
GET  /mails?view=date|contact|topic&label=&q=&page=
GET  /views/contacts           GET  /views/topics
GET  /to-sort
POST /mails/{id}/labels        (validate | reject | add)
GET  /labels                   POST /labels                  PATCH /labels/{id}
GET  /labels/{id}/rules        POST /labels/{id}/rules       DELETE /rules/{id}
GET  /reliability
GET  /welcome/suggestions      POST /welcome/validate
```

## Milestones (each one usable on its own)

| Milestone | Content | Done when |
|---|---|---|
| 1 | IMAP + sync + date view | 2 IMAP mailboxes imported over 6 months; a new mail shows up in less than 5 minutes; no modification on the server side (checked by a test). |
| 2 | Gmail API + Outlook Graph | The 3 kinds of mailboxes in the same list, duplicates merged; Gmail expiry handled cleanly. |
| 3 | Labels, rules, thread, welcome screen, contact and topic views | Import one's existing folders on the welcome screen; a mail from a known contact is labelled without AI. |
| 4 | Embeddings, history, "À trier", auto mode | Suggestions show up; a label switches to auto after 10 validations at ≥ 95%. |
| 5 | Reliability page | After 2 weeks of use, the page says what percentage of mails is filed automatically and how accurately. |
| Later | Writing back to the mailboxes, discovering folders by clustering, Jev as a suggestion for labels without history | — |

## Tests

- `pytest` on the backend, **without any network call**: connectors and Mistral API mocked.
- Mandatory tests: the sorting pipeline (thread, rules, history, switch to auto), text extraction (HTML, encodings, attachments ignored), and a test that fails if a connector calls a write method.
- Frontend: type check (`tsc`) and lint; UI tests optional in V0.
