"""create_base_app(): the Flask app every run_*.py and app.py builds on."""
import os
import secrets
from pathlib import Path

import click
from dotenv import load_dotenv
from flask import Flask, g, session

from shared.db import close_db, db_path, get_db, init_db
from shared.errors import register_error_handlers
from shared.queries import get_user, table_counts

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_base_app():
    load_dotenv(PROJECT_ROOT / ".env")

    app = Flask(
        "festflow",
        root_path=str(PROJECT_ROOT),
        template_folder="templates",
        static_folder="static",
        instance_path=str(PROJECT_ROOT / "instance"),
    )

    secret = os.getenv("SECRET_KEY")
    if not secret:
        secret = secrets.token_hex(32)
        app.logger.warning(
            "SECRET_KEY is not set in .env – using a random key. "
            "Everyone is logged out whenever the server restarts."
        )
    app.config.update(
        SECRET_KEY=secret,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,  # 1 MB
    )

    @app.before_request
    def load_current_user():
        """g.user = the logged-in user's DB row, or None. A stale session is cleared."""
        g.user = None
        user_id = session.get("user_id")
        if user_id:
            user = get_user(get_db(), user_id)
            if user is None:
                session.clear()
            else:
                g.user = user

    app.teardown_appcontext(close_db)
    register_error_handlers(app)

    @app.context_processor
    def template_helpers():
        return {
            "current_user": g.get("user"),
            "has_endpoint": lambda name: name in app.view_functions,
        }

    with app.app_context():
        init_db()

    @app.cli.command("reset-db")
    def reset_db():
        """Delete instance/festflow.db (+ -wal, -shm) and rebuild it from schema.sql + data/."""
        close_db()
        path = db_path(app)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        init_db()
        c = table_counts(get_db())
        click.echo(f"Database reset: {c['users']} users, {c['events']} events, "
                   f"{c['registrations']} registrations, {c['members']} members")

    return app
