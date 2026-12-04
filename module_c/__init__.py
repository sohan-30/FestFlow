# OWNER: C
from flask import Blueprint

module_c_bp = Blueprint("module_c", __name__, template_folder="templates")

# At the bottom: both route files import module_c_bp.
from . import checkin_routes, routes  # noqa: E402,F401
