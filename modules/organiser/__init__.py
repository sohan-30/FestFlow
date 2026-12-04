# OWNER: C
from flask import Blueprint

organiser_bp = Blueprint("organiser", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (registers the routes on organiser_bp)
