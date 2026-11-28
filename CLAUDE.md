# CLAUDE.md

Local mail sorting app: connects to mailboxes in read-only mode, shows every mail in one view, and will put contact and topic labels on each mail, learned from the user's validations. The target is described in `spec.md`; **this file describes what exists today**. When the two disagree, the code and this file are right about the present, `spec.md` about the plan.

## Where the project stands

- **Done (milestone 1 of `spec.md`)**: IMAP mailboxes, initial and incremental sync, mails by date, search, settings screen.
- **In progress (milestone 3, steps 1 to 4 of 7: backend and welcome screen)**:
  - the pipeline runs after each sync (`sorting/service.py`): thread, contact rule, known service (`domain_table`), `List-Unsubscribe`. It writes `mail_labels` and one line of the `decisions` journal per decision, including suggestions held back (`withheld` + `reason`);
  - routes: `/labels`, `/labels/defaults`, `/contact-rules`, `/folders`, `/onboarding` (import of existing folders + default labels), `/to-sort`, `POST /mails/{id}/decision` (label / remove / ignore), `GET /decisions?mail_id=`; `/mails` returns the labels of each mail and filters by `label_id`;
  - the table of known services (`labels/service_domains.csv`) is **a draft, not read until `config.DOMAIN_TABLE_REVIEWED`**; `python -m app.labels.review` lists the sender domains really imported, to review it against;
  - each mailbox has an authentication server the user confirms in the settings;
  - the welcome screen (`/welcome`, `templates/welcome/`): connect a mailbox, say for each existing folder whether it is a contact, a topic or ignored (ignored until the user chooses), tick the default labels; one `POST /onboarding`. The home page sends there while no label exists and the screen was neither done nor skipped (`localStorage`, `useFirstRun`).
  - **Left**: the "À trier" screen, the views by contact and by topic (mock-ups in `docs/maquette/`), then docs and `spec.md`. No screen yet to rename a label or to manage contact rules.
- **Milestone 4**: `sorting/history.py` and the vectors store are tested but the pipeline does not call them: no embeddings provider.
- **Not built yet**: Gmail and Outlook connectors, the switch to automatic mode (a label's mode cannot be changed by a route), every screen of milestone 3, the reliability page. The backend calls no model and no API besides the mail servers.
- **`evals/`**: the offline comparison of the sorting methods (rules, Jev, LLM, history), on two public mailboxes (Enron) whose reports are versioned. This is where every figure about sorting quality comes from.
- **No figure without a source**: a number about sorting quality is only written (README, spec, comments) if a report committed under `evals/datasets/` gives it. `spec.md` ("What the evals show") quotes the two Enron reports; `DECISIONS.md` records the choices behind them and when they were made.

## Structure

- `backend/`: Python 3.11+, FastAPI, SQLite (`data/app.db`), IMAP connector.
- `frontend/`: Next.js (App Router, TypeScript). Only talks to the backend on `http://localhost:8000`.
- `shared/`: what the app and the evals must have in common. Standard library only, Python 3.8+. **The only implementation**: the backend and the evals both import it, so the evals measure what the app does. Never copy it into `backend/` or `evals/`.
  - `mailtext/`: from a raw mail to the stored excerpt, to its header signals (List-Unsubscribe, sender authentication) and to the text shown to a model.
  - `mailsort/`: the vote of the nearest neighbors (`vote_shares`, `ranked_vote`), `K_NEIGHBORS`, `TOP_N`, the webmail list.
- `evals/`: standalone, standard library only, run with `python3 -m app.main <command>` from `evals/`. See `evals/README.md`.

### Backend: one folder per domain

```
backend/app/
├── main.py            uvicorn entry point
├── application.py     builds the FastAPI app (routers, background sync task)
├── config.py          every tunable setting
├── database/          SQLite engine and sessions
├── accounts/          router.py (routes), service.py (detected authentication server), model.py (table), type.py (inputs / outputs)
├── mails/             router.py, service.py (one mail per Message-ID), model.py, type.py, extraction.py (re-exports shared/mailtext)
├── sync/              router.py, service.py
├── connectors/        base.py (interface), type.py, imap/client.py (read-only wrapper), imap/connector.py
├── labels/            router.py, service.py (labels, rules, import of folders), model.py (labels, contact_rules, mail_labels), type.py (vocabulary, which validations vote, which sources only propose, schemas), defaults.py + service_domains.csv (default labels, known services), review.py (sender domains report)
├── embeddings/        base.py (provider interface, none configured), model.py, store.py (vectors in SQLite)
├── sorting/           router.py, service.py (the pipeline), corrections.py (the user's decisions), type.py (Suggestion, Withheld, actions), thread.py, rules.py, domains.py, newsletter.py, history.py, examples.py, model.py (decisions journal)
└── keychain/          mailbox passwords (keyring)
backend/tests/         pytest, no network
```

- A domain organises its files by role: `router.py` (routes), `service.py` (logic), `model.py` (SQLModel table), `type.py` (schemas, dataclasses, types).
- Absolute imports between domains (`from app.mails.model import Mail`), relative imports inside a domain (`from .type import …`).
- A new table is declared in `<domain>/model.py` and imported in `database/database.py`. A new column on an existing table is added to existing databases by `migrate()` (same file): it must be optional or have a constant default.

### Evals

```
evals/
├── app/
│   ├── main.py, config.py     commands and every setting (split shares, thresholds grid, target…)
│   ├── privacy.py             what may be sent to an API; pseudonyms (--anonymize)
│   ├── dataset/               builders (imap/, enron/), selection.py (temporal split, "no folder" class)
│   ├── prepare/               folders.csv: the folders and their descriptions
│   ├── methods/<method>/      rules, jev, llm, history: code + a short doc each
│   ├── evaluation/            evaluate.py (orchestration), metrics.py (rates, Wilson), thresholds.py
│   ├── report/                report.md (one function per section), results_detail.csv
│   └── api/                   HTTP client with retries, cache of the answers
├── tests/                     unittest, no network: `python3 -m unittest discover -s tests -t .`
├── datasets/                  PUBLIC datasets, versioned with their cache and report (Enron)
├── example/                   60 fictional mails
└── private/                   real mails: ignored by git, never committed
```

### Frontend: thin pages, screens in `templates/`

```
frontend/src/
├── app/           pages (App Router): they only render a template
├── templates/     screens by domain: <Screen>.tsx, its hook, content.ts, components/<kebab-name>/<Component>.tsx
├── layouts/       shared page layout (main-layout)
├── api/           one <domain>.api.ts file per backend domain; zod schemas and their types in api/types/
├── hooks/         hooks used by two screens or more (useAccountForm)
├── config/        axiosConfig.ts: the axios instance and its response interceptor (errors → French message)
├── constants/     global constants (API URL)
└── utils/         pure functions (dates)
```

- No plain text in the JSX: the texts of a screen live in the `content.ts` of its template (`MAILS_CONTENT`, `SETTINGS_CONTENT`: pure `as const` data, `{x}` placeholders filled with `interpolate` from `utils/content.ts`); texts reused everywhere live in `constants/content.ts` (`SHARED_CONTENT`).
- No Tailwind classes in the JSX: they go in a `styles` object used as `className={styles.header}`. Three entries or fewer: a `const styles = {…}` at the top of the component file. More: a `<kebab-name>.styles.ts` file next to the component, with `styles` as default export.
- A single-use hook or component lives next to its consumer; it only moves up to `src/hooks/` or `src/components/` once a second screen uses it.

## Commands

- Backend: `cd backend && uv run uvicorn app.main:app --reload --port 8000` (Python 3.11 and dependencies managed by uv: `uv sync`, which also installs `shared/mailtext` in editable mode)
- Backend tests: `cd backend && uv run pytest`
- Evals tests: `cd evals && python3 -m unittest discover -s tests -t .`
- Rebuild the published report without any key: `cd evals && python3 -m app.main run --dataset datasets/<name> --chronological --curve --offline`
- Frontend: `cd frontend && npm run dev`
- Frontend checks: `cd frontend && npm run lint && npx tsc --noEmit`
- Docker (both services): `docker compose up --build` → frontend on `http://localhost:3000`, API on `http://localhost:8000`. Change ports with `FRONTEND_PORT` / `BACKEND_PORT` (e.g. `FRONTEND_PORT=3100 docker compose up --build`). The backend image is built from the repository root (it needs `shared/`). The database and the mailbox passwords live in the `data` and `keychain` volumes.

## Absolute rules

1. **Read-only on the mailboxes.** IMAP: every command goes through `ReadOnlyClient` (`readonly=True`, `BODY.PEEK` only). Never add a call that moves, deletes, marks as read or labels a mail on the server. "Moving" a mail in the app means a local label, nothing else. This is a guarantee of the code, not of the credential: an IMAP password gives full rights.
2. **Secrets out of SQLite, the logs and the repository.** Mailbox passwords go through `keyring`. Without a system keychain (Docker, WSL) the fallback is a plaintext file readable by its owner only: say so when it matters. `.env` is in `.gitignore`.
3. **No mail content in the logs**: identifiers and counters only.
4. **No network call in the tests.** Never run a real sync or a paid call unless I ask.
5. **Real mails never leave the computer as they are.** The evals only send a dataset to an API when it is public (`evals/datasets/`, `evals/example/`) or pseudonymized (`--anonymize`); `evals/app/privacy.py` enforces it. Real mails and anything derived from them (CSV, cache, report) stay under `evals/private/`, ignored by git: check with `git check-ignore` before creating such a file elsewhere.
6. Networks used today: the mail servers (app); TypeSafe (Jev) and Mistral (LLM, embeddings) in the evals only.

## Conventions

- **Code in English**: identifiers, comments, file and folder names, API routes, tables and columns, log messages.
- **Interface in French**: everything shown to the user (UI text, and error messages returned by the API and displayed as is).
- A threshold or a sorting parameter is set in a single configuration file, never hard-coded. A value shared by the app and the evals (excerpt length) is set in `shared/mailtext`.
- **A threshold is chosen on the validation split and verified on the test split**, never read on the mails used to announce the result. Every rate comes with its count and its Wilson interval (`evaluation/metrics.py`).
- The sorting engine follows the order of `spec.md` (thread → rules → history → to sort); for topic labels the known services and `List-Unsubscribe` come after the thread. Running the pipeline twice must change nothing (`sort_mails`, `again=True` after a change of labels, rules or server). Every step returns a `Suggestion` (`sorting/type.py`) with its `source`, `confidence` and `method_version`; rules only exist for contact labels.
- **`domain_table` and `list_unsubscribe` only propose** (`PROPOSING_SOURCES`), and the table of services only applies to a sender domain the mail server authenticated (`DECISIONS.md` 8 and 9). Contact rules written by the user validate directly.
- **A mail keeps its `id`**: labels, decisions and vectors point to it. Never delete and re-create mails of a folder; match them (`sync/service.py`, `same_mail_key`).
- **Only examples vote**: labels validated by the user, a rule, the thread or an import. A label validated by the engine (`validated_by = auto`) never votes and is never copied along a thread (`sorting/examples.py`, `DECISIONS.md` 6).
- Every decision, of the engine and of the user, is a line of the `decisions` journal (append-only) with the prediction, the confidence and the method version at that time (`sorting/type.py`, `Action`). Importing a folder is not a prediction: no line.
- Only the history has a confidence score to show; the other sources apply or not, the API gives their reason (`MailLabelOut.detail`) and no score.
- Work milestone by milestone: propose a short plan, implement it, make the tests pass, then summarise what works and what is left.
- Ask before adding a dependency that is not listed in `spec.md`. The evals stay installable with nothing; a local model would be an optional, separate dependency.
