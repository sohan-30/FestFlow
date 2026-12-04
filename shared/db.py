"""SQLite access shared by every module.

- get_db():      one connection per request, kept in flask.g, closed by close_db() on teardown.
- transaction(): BEGIN IMMEDIATE ... COMMIT (ROLLBACK + re-raise on error).
- next_id():     next R010 / EV16 style ID; call it inside transaction().
All SQL values go through ? placeholders.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DB_FILENAME = "festflow.db"

# Only these (table, column) pairs may be used by next_id(). Table/column names cannot be
# ? placeholders, so they are checked against this fixed list before being put into SQL.
_ID_COLUMNS = {
    ("registrations", "registration_id"),
    ("events", "event_id"),
}


def db_path(app=None):
    """Absolute path of the SQLite file: <project>/instance/festflow.db."""
    app = app or current_app
    os.makedirs(app.instance_path, exist_ok=True)
    return os.path.join(app.instance_path, DB_FILENAME)


def _connect(path):
    # isolation_level=None: no hidden transactions; we open them explicitly with transaction().
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def get_db():
    """This request's connection (created on first use)."""
    if "db" not in g:
        g.db = _connect(db_path())
    return g.db


def close_db(exc=None):
    """Teardown hook: close the request's connection if one was opened."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    """Create tables and the view (idempotent), then seed from data/ if events is empty."""
    from shared.seed import seed_if_empty  # local import: seed.py imports transaction from here

    conn = get_db()
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    seed_if_empty(conn)


@contextmanager
def transaction(conn):
    """Write transaction. BEGIN IMMEDIATE takes the write lock up front, so two requests
    cannot both read 'one seat left' and both insert."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def next_id(conn, table, column, prefix, width):
    """Next ID after the highest existing one, e.g. next_id(conn, "registrations",
    "registration_id", "R", 3) -> "R010"; next_id(conn, "events", "event_id", "EV", 2) -> "EV16".

    Must run inside transaction() so no other writer can take the same ID before we insert.
    """
    if (table, column) not in _ID_COLUMNS:
        raise ValueError(f"next_id: ({table}, {column}) is not an allowed ID column")
    if not conn.in_transaction:
        raise RuntimeError("next_id must be called inside transaction(conn)")

    # table/column are from the allow-list above; the user-facing value (prefix) is a placeholder.
    rows = conn.execute(
        f"SELECT {column} FROM {table} WHERE {column} LIKE ?", (prefix + "%",)
    ).fetchall()
    highest = 0
    for (value,) in rows:
        suffix = value[len(prefix):]
        if value.startswith(prefix) and suffix.isdigit():
            highest = max(highest, int(suffix))
    return f"{prefix}{highest + 1:0{width}d}"
