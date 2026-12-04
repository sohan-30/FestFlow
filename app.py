# OWNER: A
"""FestFlow – Campus Fest Event Manager.

Run:      flask --app app run
Reset DB: flask --app app reset-db
"""
import os

import click
from dotenv import load_dotenv
from flask import Flask

from core.auth import current_user
from core.db import close_db, init_db


def create_app():
    load_dotenv()

    app = Flask(__name__, instance_relative_config=True)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or "dev-only-change-me"
    os.makedirs(app.instance_path, exist_ok=True)
    app.config["DATABASE"] = os.path.join(app.instance_path, "festflow.db")

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    from modules.auth import auth_bp
    from modules.checkin import checkin_bp
    from modules.events import events_bp
    from modules.festbot import festbot_bp
    from modules.organiser import organiser_bp

    for bp in (auth_bp, festbot_bp, events_bp, organiser_bp, checkin_bp):
        app.register_blueprint(bp)

    @app.context_processor
    def inject_user():
        return {"user": current_user()}

    @app.cli.command("reset-db")
    def reset_db():
        """Delete the SQLite file and rebuild it from schema.sql + data/*.csv."""
        close_db()
        path = app.config["DATABASE"]
        if os.path.exists(path):
            os.remove(path)
        init_db()
        click.echo(f"Database reset: {path}")

    return app
