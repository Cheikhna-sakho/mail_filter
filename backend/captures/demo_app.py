"""The app on the demo database: `uvicorn captures.demo_app:app` (from backend/).

Same routes and same code as the real app, with three guarantees:
- its own database (`MAILFILTER_DEMO_DB`, by default backend/captures/data/demo.db), never
  the database of the app;
- no mail server: there is no background sync, and opening an IMAP connection raises;
- no system keychain: secrets would go to memory and vanish with the process.
"""

import os
from pathlib import Path

import keyring
import keyring.backend
import keyring.errors

from app import config
from app.application import create_app

DEFAULT_DEMO_DB = Path(__file__).resolve().parent / "data" / "demo.db"


def demo_db_path() -> Path:
    path = Path(os.environ.get("MAILFILTER_DEMO_DB", DEFAULT_DEMO_DB)).resolve()
    if path == Path(config.DB_PATH).resolve():
        raise SystemExit(f"Refusing to use the database of the app as the demo database: {path}")
    return path


class MemoryKeyring(keyring.backend.KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.secrets = {}

    def set_password(self, service, user, password):
        self.secrets[(service, user)] = password

    def get_password(self, service, user):
        return self.secrets.get((service, user))

    def delete_password(self, service, user):
        if self.secrets.pop((service, user), None) is None:
            raise keyring.errors.PasswordDeleteError("absent")


def no_mail_server(*args, **kwargs):
    raise ConnectionError("The demo app never connects to a mail server.")


def create_demo_app():
    keyring.set_keyring(MemoryKeyring())
    return create_app(db_path=demo_db_path(), imap_client_factory=no_mail_server, background_sync=False)


app = create_demo_app() if __name__ == "captures.demo_app" else None
