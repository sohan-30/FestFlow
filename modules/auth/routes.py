# OWNER: A
from flask import flash, redirect, render_template, request, session, url_for

from core.auth import current_user, role_required
from core.db import get_db

from . import auth_bp


@auth_bp.route("/")
def home():
    """Send each role to its start screen."""
    user = current_user()
    if user is None:
        return redirect(url_for("auth.login"))
    if user["role"] == "organiser":
        return redirect(url_for("organiser.dashboard"))
    if user["role"] == "participant":
        return redirect(url_for("events.catalogue"))
    session.clear()
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Demo login: pick any user from the list (no passwords)."""
    db = get_db()
    if request.method == "POST":
        user_id = request.form.get("user_id", "").strip()
        row = db.execute(
            "SELECT user_id, name, role FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            flash("Please choose a valid user.", "danger")
            return redirect(url_for("auth.login"))
        session.clear()
        session["user_id"] = row["user_id"]
        session["role"] = row["role"]
        session["name"] = row["name"]
        flash(f"Welcome, {row['name']}!", "success")
        return redirect(url_for("auth.home"))

    users = db.execute(
        "SELECT user_id, name, role FROM users ORDER BY role, name"
    ).fetchall()
    return render_template("auth/login.html", users=users)


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/me/registrations")
@role_required("participant")
def my_registrations():
    """STUB (owner A): list the participant's registrations (as leader or team member) with ticket IDs."""
    # TODO – owner A:
    #   SELECT registrations the current user is a member of (via registration_members),
    #   joined with events; show ticket ID, event, date/time, venue, team, status, checked-in.
    #   Show a Cancel button (POST auth.cancel) for confirmed, not-checked-in registrations
    #   where the current user is the leader.
    return render_template("auth/my_registrations.html")


@auth_bp.route("/me/registrations/<registration_id>/cancel", methods=["POST"])
@role_required("participant")
def cancel(registration_id):
    """STUB (owner A): cancel one of the participant's own registrations."""
    # TODO – owner A:
    #   cancel = UPDATE status to 'cancelled' (never DELETE); the view frees the seat.
    #   Only the leader may cancel, only if status='confirmed'; check rowcount and flash the result.
    flash(f"TODO – owner A: cancelling {registration_id} is not implemented yet.", "info")
    return redirect(url_for("auth.my_registrations"))
