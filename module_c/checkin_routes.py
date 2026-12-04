# OWNER: C
from flask import flash, g, redirect, render_template, request, url_for

from shared.auth import login_required, role_required
from shared.db import get_db

from . import checkin_service as service
from . import module_c_bp


@module_c_bp.route("/checkin")
@login_required
@role_required("organiser")
def checkin():
    """Check-in desk with ticket-ID input, live attendance count, and recent check-ins."""
    db = get_db()
    checked_in = service.attendance_count(db)
    total_registered = service.total_confirmed_count(db)
    recent = service.recent_check_ins(db)
    return render_template(
        "module_c/desk.html",
        checked_in=checked_in,
        total_registered=total_registered,
        recent_check_ins=recent,
    )


@module_c_bp.route("/checkin", methods=["POST"])
@login_required
@role_required("organiser")
def check():
    """Check in one ticket by registration_id / ticket_id."""
    registration_id = (
        request.form.get("registration_id") or request.form.get("ticket_id") or ""
    ).strip().upper()
    ok, msg = service.check_in(get_db(), registration_id, g.user["user_id"])
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("module_c.checkin"), code=303)
