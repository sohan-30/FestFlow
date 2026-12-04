"""Login and role guards used by every module.

    from shared.auth import login_required, role_required

    @module_b_bp.route("/events")
    @login_required
    @role_required("participant")
    def catalogue(): ...

Pages get a flash message + redirect; JSON endpoints get {"ok": false, "error": ...} with 401/403.
"""
from functools import wraps

from flask import flash, g, jsonify, redirect, request, url_for

LOGIN_MESSAGE = "Please log in first."


def wants_json():
    """True for fetch()/API calls that must never receive HTML or a redirect."""
    return request.is_json or request.path.endswith("/ask")


def safe_next(url):
    """Only allow same-site paths like "/events?day=…"; anything else goes home.

    Rejects "//evil.com" and "/\\evil.com", which browsers treat as another site.
    """
    if url and url.startswith("/") and not url.startswith("//") and "\\" not in url:
        return url
    return url_for("module_a.home")


def _current_path():
    """The path (plus query string, if any) to come back to after login."""
    return request.full_path if request.query_string else request.path


def _not_logged_in():
    if wants_json():
        return jsonify(ok=False, error=LOGIN_MESSAGE), 401
    flash(LOGIN_MESSAGE, "warning")
    return redirect(url_for("module_a.login", next=_current_path()))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return _not_logged_in()
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    """Allow only users whose role is one of `roles` ('participant', 'organiser')."""
    allowed = " and ".join(f"{r}s" for r in roles)
    message = f"This page is only for {allowed}."

    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = g.get("user")
            if user is None:
                return _not_logged_in()
            if user["role"] not in roles:
                if wants_json():
                    return jsonify(ok=False, error=message), 403
                flash(message, "danger")
                return redirect(url_for("module_a.home"))
            return view(*args, **kwargs)

        return wrapped

    return decorator
