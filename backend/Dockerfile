# syntax=docker/dockerfile:1
# Build context: the repository root (see docker-compose.yml), because the backend
# depends on shared/mailtext, the text extraction it has in common with evals/.

FROM python:3.11-slim

# uv installs the dependencies from pyproject.toml + uv.lock (same as local dev).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    # SQLite database: on the `data` volume.
    MAILFILTER_DB=/data/app.db \
    # No system keychain in a container: keyring uses the keyrings.alt file,
    # stored on its own `keychain` volume (kept apart from the database).
    PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring \
    XDG_DATA_HOME=/keychain

WORKDIR /app

# Dependencies first: this layer is reused as long as the lock file does not change.
# shared/ sits where the lock file expects it: ../shared, seen from /app.
COPY shared /shared
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev

COPY backend/app ./app

# Unprivileged user, owner of the two volumes.
RUN useradd --create-home --uid 1000 app && \
    mkdir -p /data /keychain && \
    chown -R app:app /data /keychain
USER app

EXPOSE 8000

CMD ["/app/.venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
