import re

from flask import (current_app, flash, g, jsonify, redirect, render_template, request, session,
                   url_for)

from shared.auth import login_required, role_required, safe_next
from shared.db import get_db
from shared.queries import get_user, list_users

from . import module_a_bp, services

TICKET_ID = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


def _has(endpoint):
    return endpoint in current_app.view_functions


# ---------------------------------------------------------------- home / login / logout

@module_a_bp.route("/")
def home():
    """Send each role to its start screen."""
    if g.user is None:
        return redirect(url_for("module_a.login"))
    if g.user["role"] == "participant":
        if _has("module_b.catalogue"):
            return redirect(url_for("module_b.catalogue"))
        return redirect(url_for("module_a.my_registrations"))
    if _has("module_c.dashboard"):
        return redirect(url_for("module_c.dashboard"))
    return render_template("module_a/organiser_placeholder.html")


@module_a_bp.route("/login", methods=["GET", "POST"])
def login():
    """Pick a user from the list (no passwords in this demo)."""
    next_url = request.values.get("next", "")
    if request.method == "POST":
        user_id = request.form.get("user_id", "").strip()
        user = get_user(get_db(), user_id) if user_id else None
        if user is None:
            flash("Please choose a valid user from the list.", "danger")
            return render_template("module_a/login.html", users=list_users(get_db()),
                                   next_url=next_url), 400
        session.clear()
        session["user_id"] = user["user_id"]
        session["role"] = user["role"]
        session["name"] = user["name"]
        flash(f"Logged in as {user['name']} ({user['role']})", "success")
        return redirect(safe_next(next_url))

    return render_template("module_a/login.html", users=list_users(get_db()), next_url=next_url)


@module_a_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("module_a.login"))


# ---------------------------------------------------------------- My Registrations

@module_a_bp.route("/me/registrations")
@login_required
@role_required("participant")
def my_registrations():
    rows = services.my_registrations(get_db(), g.user["user_id"])
    return render_template("module_a/my_registrations.html", registrations=rows)


@module_a_bp.route("/me/registrations/<registration_id>/cancel", methods=["POST"])
@login_required
@role_required("participant")
def cancel(registration_id):
    """Post/Redirect/Get: always redirect back, so refreshing never re-submits the cancel."""
    if not TICKET_ID.match(registration_id):
        flash("That ticket ID is not valid.", "danger")
        return redirect(url_for("module_a.my_registrations"))
    ok, message, _status = services.cancel_registration(get_db(), registration_id, g.user["user_id"])
    flash(message, "success" if ok else "danger")
    return redirect(url_for("module_a.my_registrations"))


# ---------------------------------------------------------------- FestBot

@module_a_bp.route("/festbot")
@login_required
@role_required("participant")
def festbot():
    return render_template("module_a/festbot.html")


@module_a_bp.route("/festbot/ask", methods=["POST"])
@login_required
@role_required("participant")
def festbot_ask():
    """JSON in: {"question": "..."}. JSON out, always (never HTML)."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get("question"), str):
        return jsonify(ok=False, error='Send JSON like {"question": "..."}.'), 400
    result = services.festbot_answer(get_db(), g.user, body["question"])
    status = result.pop("status", 200)
    return jsonify(result), status
