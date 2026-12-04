# OWNER: C
from flask import flash, redirect, render_template, request, url_for

from core.auth import current_user, role_required
from core.db import get_db

from . import checkin_bp, service


@checkin_bp.route("/checkin")
@role_required("organiser")
def desk():
    """Check-in desk with ticket-ID input, live attendance count, and recent check-ins."""
    db = get_db()
    checked_in = service.attendance_count(db)
    total_registered = service.total_confirmed_count(db)
    recent = service.recent_check_ins(db)
    return render_template(
        "checkin/desk.html",
        checked_in=checked_in,
        total_registered=total_registered,
        recent_check_ins=recent,
    )


@checkin_bp.route("/checkin", methods=["POST"])
@role_required("organiser")
def check():
    """Check in one ticket by registration_id / ticket_id."""
    registration_id = (
        request.form.get("registration_id") or request.form.get("ticket_id") or ""
    ).strip().upper()
    ok, msg = service.check_in(get_db(), registration_id, current_user()["user_id"])
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("checkin.desk"))
