# OWNER: C
from flask import flash, redirect, render_template, request, url_for

from core.auth import role_required

from . import checkin_bp


@checkin_bp.route("/checkin")
@role_required("organiser")
def desk():
    """STUB (owner C): check-in desk with a ticket-ID box and the attendance count."""
    # TODO – owner C: show service.attendance_count(get_db()) and recent check-ins.
    return render_template("checkin/desk.html")


@checkin_bp.route("/checkin", methods=["POST"])
@role_required("organiser")
def check():
    """STUB (owner C): check in one ticket."""
    # TODO – owner C:
    #   ok, msg = service.check_in(get_db(), registration_id, current_user()['user_id'])
    #   flash(msg, 'success' if ok else 'danger'); redirect to checkin.desk.
    registration_id = request.form.get("registration_id", "").strip().upper()
    flash(f"TODO – owner C: check-in for {registration_id or '(empty)'} is not implemented yet.", "info")
    return redirect(url_for("checkin.desk"))
