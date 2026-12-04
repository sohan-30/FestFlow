# OWNER: A
"""Session-based login helpers and role guards."""
from functools import wraps

from flask import flash, redirect, session, url_for


def current_user():
    """{'user_id', 'role', 'name'} for the logged-in user, or None."""
    if "user_id" not in session:
        return None
    return {
        "user_id": session["user_id"],
        "role": session.get("role"),
        "name": session.get("name"),
    }


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(role):
    """Allow only users whose role is `role` ('participant' or 'organiser'). Implies login_required."""

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                flash("Please log in first.", "warning")
                return redirect(url_for("auth.login"))
            if user["role"] != role:
                flash(f"This page is only for {role}s.", "danger")
                return redirect(url_for("auth.home"))
            return view(*args, **kwargs)

        return wrapped

    return decorator
