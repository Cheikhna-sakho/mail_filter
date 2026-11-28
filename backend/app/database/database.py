"""SQLite database access.

Each table is declared in its own domain (`<domain>/model.py`); they are imported here
so they are registered before the schema is created.
"""

from pathlib import Path

from sqlalchemy import inspect, text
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
    migrate(engine)
    return engine


def _sql_default(column) -> str:
    value = column.default.arg if column.default is not None and column.default.is_scalar else None
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    raise RuntimeError(f"Column {column.table.name}.{column.name} cannot be added to an existing "
                       "table: it is required and has no constant default.")


def migrate(engine) -> list:
    """Adds the columns that the models declare and an existing database lacks.

    `create_all` creates missing tables but never touches an existing one. A new column is
    added with ALTER TABLE: empty (NULL) on the rows already there when it is optional, with
    its constant default otherwise. Nothing is ever dropped, renamed or retyped here.
    Returns the "table.column" names it added."""
    added = []
    with engine.begin() as connection:
        existing_tables = set(inspect(connection).get_table_names())
        for table in SQLModel.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            existing = {c["name"] for c in inspect(connection).get_columns(table.name)}
            for column in table.columns:
                if column.name in existing:
                    continue
                definition = f'"{column.name}" {column.type.compile(engine.dialect)}'
                if not column.nullable:
                    definition += f" NOT NULL DEFAULT {_sql_default(column)}"
                connection.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN {definition}'))
                if column.index:
                    connection.execute(text(f'CREATE INDEX IF NOT EXISTS "ix_{table.name}_{column.name}" '
                                            f'ON "{table.name}" ("{column.name}")'))
                added.append(f"{table.name}.{column.name}")
    return added


def session(engine) -> Session:
    return Session(engine, expire_on_commit=False)
