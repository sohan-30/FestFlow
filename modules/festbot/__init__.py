# OWNER: A
from flask import Blueprint

festbot_bp = Blueprint("festbot", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (registers the routes on festbot_bp)
