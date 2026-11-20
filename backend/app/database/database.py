"""SQLite database access.

Each table is declared in its own domain (`<domain>/model.py`); they are imported here
so they are registered before the schema is created.
"""

from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from app.accounts.model import Account  # noqa: F401
from app.embeddings.model import Embedding  # noqa: F401
from app.labels.model import ContactRule, Label, MailLabel  # noqa: F401
from app.mails.model import Mail  # noqa: F401
from app.sorting.model import Decision  # noqa: F401


def create_db_engine(path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    return engine


def session(engine) -> Session:
    return Session(engine, expire_on_commit=False)
