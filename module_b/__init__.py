# OWNER: B
from flask import Blueprint

module_b_bp = Blueprint("module_b", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (at the bottom: routes.py imports module_b_bp)
