# OWNER: C
from flask import Blueprint

checkin_bp = Blueprint("checkin", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (registers the routes on checkin_bp)
