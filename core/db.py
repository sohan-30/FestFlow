# OWNER: A
"""SQLite access: one connection per request, stored in flask.g."""
import sqlite3
from pathlib import Path

from flask import current_app, g

from core.seed import seed_from_csv

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema.sql"


def get_db():
    """Return this request's connection (rows behave like dicts, foreign keys enforced)."""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(exc=None):
    """Teardown hook: close the request's connection if one was opened."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    """Create tables/views (idempotent), then seed from data/*.csv if the events table is empty."""
    conn = get_db()
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    seed_from_csv(conn)
