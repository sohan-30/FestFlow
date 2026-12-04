"""Friendly error pages. Users never see stack traces, SQL or keys; the full traceback goes to the log."""
import sqlite3

from flask import jsonify, render_template
from werkzeug.exceptions import HTTPException

from shared.auth import wants_json

MESSAGES = {
    400: "That request didn't look right. Please check what you entered and try again.",
    401: "Please log in first.",
    403: "You don't have permission to do that.",
    404: "We couldn't find that page.",
    405: "That action isn't allowed on this page.",
    413: "That upload is too large.",
    429: "Too many requests. Please slow down.",
    500: "Something went wrong on our side. Please try again.",
    503: "The database is busy, please retry.",
}


def _respond(status, message):
    if wants_json():
        return jsonify(ok=False, error=message), status
    return render_template("error.html", status=status, message=message), status


def register_error_handlers(app):
    def handle_http(error):
        code = error.code or 500
        return _respond(code, MESSAGES.get(code, error.name))

    for code in (400, 403, 404, 405):
        app.register_error_handler(code, handle_http)

    @app.errorhandler(500)
    def handle_500(error):
        return _respond(500, MESSAGES[500])

    @app.errorhandler(sqlite3.OperationalError)
    def handle_db_busy(error):
        app.logger.exception("Database error")
        return _respond(503, MESSAGES[503])

    @app.errorhandler(Exception)
    def handle_any(error):
        if isinstance(error, HTTPException):  # e.g. 413, 429 – no dedicated handler above
            return handle_http(error)
        app.logger.exception("Unhandled error")
        return _respond(500, MESSAGES[500])
