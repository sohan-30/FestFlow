from flask import Blueprint

module_a_bp = Blueprint("module_a", __name__, template_folder="templates")

from . import routes  # noqa: E402,F401  (at the bottom: routes.py imports module_a_bp)
