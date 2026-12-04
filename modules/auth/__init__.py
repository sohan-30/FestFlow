# OWNER: A
from flask import Blueprint

auth_bp = Blueprint("auth", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (registers the routes on auth_bp)
