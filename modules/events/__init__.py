# OWNER: B
from flask import Blueprint

events_bp = Blueprint("events", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (registers the routes on events_bp)
