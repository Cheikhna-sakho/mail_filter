# CLAUDE.md

Local mail sorting app: connects to several mailboxes in read-only mode, contact and topic labels learned from the user's validations. The full specification is in `spec.md`: read it before any new milestone.

## Structure

- `backend/`: Python 3.11+, FastAPI, SQLite (`data/app.db`), IMAP / Gmail / Outlook connectors, sorting engine in `backend/app/sorting/`.
- `frontend/`: Next.js (App Router, TypeScript). Only talks to the backend on `http://localhost:8000`.
- `evals/`: standalone evaluation of the sorting methods on mails whose right folder is known (`python3 -m app.main <command>` from `evals/`, standard library only). `app/dataset/` builds the dataset, `app/methods/<method>/` holds one sorting method each (rules, Jev, LLM, history) with a short doc, `app/evaluation/` runs them, `app/report/` writes the report. Do not modify unless asked.

### Backend: one folder per domain

```
backend/app/
├── main.py            uvicorn entry point
├── application.py     builds the FastAPI app (routers, background task)
├── config.py          every tunable setting
├── database/          SQLite engine and sessions
├── accounts/          router.py (routes), model.py (table), type.py (inputs / outputs)
├── mails/             router.py, model.py, type.py, extraction.py
├── sync/              router.py, service.py
├── connectors/        base.py (interface), type.py, one folder per provider (imap/client.py, imap/connector.py)
└── keychain/          secrets in the system keychain
backend/tests/         pytest, no network
```

- A domain organises its files by role: `router.py` (routes), `service.py` (logic), `model.py` (SQLModel table), `type.py` (schemas, dataclasses, types).
- Absolute imports between domains (`from app.mails.model import Mail`), relative imports inside a domain (`from .type import …`).
- A new table is declared in `<domain>/model.py` and imported in `database/database.py`.

### Frontend: thin pages, screens in `templates/`

```
frontend/src/
├── app/           pages (App Router): they only render a template
├── templates/     screens by domain: <Screen>.tsx, its hook, content.ts, components/<kebab-name>/<Component>.tsx
├── layouts/       shared page layout (main-layout)
├── api/           one <domain>.api.ts file per backend domain; zod schemas and their types in api/types/
├── config/        axiosConfig.ts: the axios instance and its response interceptor (errors → French message)
├── constants/     global constants (API URL)
└── utils/         pure functions (dates)
```

- No plain text in the JSX: the texts of a screen live in the `content.ts` of its template (`MAILS_CONTENT`, `SETTINGS_CONTENT`: pure `as const` data, `{x}` placeholders filled with `interpolate` from `utils/content.ts`); texts reused everywhere live in `constants/content.ts` (`SHARED_CONTENT`).
- No Tailwind classes in the JSX: they go in a `styles` object used as `className={styles.header}`. Three entries or fewer: a `const styles = {…}` at the top of the component file. More: a `<kebab-name>.styles.ts` file next to the component, with `styles` as default export.
- A single-use hook or component lives next to its consumer; it only moves up to `src/hooks/` or `src/components/` once a second screen uses it.

## Commands

- Backend: `cd backend && uv run uvicorn app.main:app --reload --port 8000` (Python 3.11 and dependencies managed by uv: `uv sync`)
- Backend tests: `cd backend && uv run pytest`
- Frontend: `cd frontend && npm run dev`
- Frontend checks: `cd frontend && npm run lint && npx tsc --noEmit`
- Docker (both services): `docker compose up --build` → frontend on `http://localhost:3000`, API on `http://localhost:8000`. Change ports with `FRONTEND_PORT` / `BACKEND_PORT` (e.g. `FRONTEND_PORT=3100 docker compose up --build`). The database and the mailbox passwords live in the `data` and `keychain` volumes.

## Absolute rules

1. **Read-only on the mailboxes.** IMAP: `readonly=True` and `BODY.PEEK` only. Gmail: `gmail.readonly` scope. Graph: `Mail.Read`. Never add a call that moves, deletes, marks as read or labels a mail without an explicit request.
2. **Secrets in the keychain** (`keyring`), never in SQLite, the logs or the repository. `.env` is in `.gitignore`.
3. **No mail content in the logs**: identifiers and counters only.
4. **No network call in the tests**: mock the connectors and the Mistral API. Never run a real sync or a paid call unless I ask.
5. Only allowed networks: the mail servers and the Mistral API (embeddings).

## Conventions

- **Code in English**: identifiers, comments, file and folder names, API routes, tables and columns, log messages.
- **Interface in French**: everything shown to the user (UI text, and error messages returned by the API and displayed as is).
- The sorting engine follows the order of `spec.md` (thread → rules → history → to sort). Any new suggestion source goes through `sorting/pipeline.py` and writes to `mail_labels` with its `source` and `confidence`.
- A threshold or a sorting parameter is set in a single configuration file, never hard-coded.
- Work milestone by milestone: propose a short plan, implement it, make the tests pass, then summarise what works and what is left.
- Ask before adding a dependency that is not listed in `spec.md`.
