# OWNER: B
from flask import abort, flash, g, redirect, render_template, request, url_for

from shared.auth import login_required, role_required
from shared.db import get_db

from . import module_b_bp, rules


EVENTS_WITH_SEATS = """
    SELECT e.*, s.seats_left
    FROM events AS e
    JOIN event_seats AS s ON s.event_id = e.event_id
"""


def _catalogue_filters():
    filters = {
        "q": request.args.get("q", "").strip(),
        "day": request.args.get("day", ""),
        "category": request.args.get("category", ""),
        "available": "1" if request.args.get("available") == "1" else "",
    }
    return {name: value for name, value in filters.items() if value}


@module_b_bp.route("/events")
@login_required
@role_required("participant")
def catalogue():
    """Show the participant catalogue with optional filters."""
    db = get_db()
    filters = _catalogue_filters()
    conditions = []
    params = []
    if "q" in filters:
        db.create_function("casefold", 1, str.casefold, deterministic=True)
        conditions.append("instr(casefold(e.event_name), ?) > 0")
        params.append(filters["q"].casefold())
    if "day" in filters:
        conditions.append("e.date = ?")
        params.append(filters["day"])
    if "category" in filters:
        conditions.append("e.category = ?")
        params.append(filters["category"])
    if "available" in filters:
        conditions.append("s.seats_left > 0")

    query = EVENTS_WITH_SEATS
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY e.date, e.start_time, e.event_name"
    events = db.execute(query, params).fetchall()
    days = db.execute("SELECT DISTINCT date FROM events ORDER BY date").fetchall()
    categories = db.execute("SELECT DISTINCT category FROM events ORDER BY category").fetchall()
    return render_template(
        "module_b/catalogue.html", events=events, days=days, categories=categories, filters=filters
    )


def _render_detail(event_id, *, teammate_slots=(), team_name="", error=None):
    db = get_db()
    event = db.execute(EVENTS_WITH_SEATS + " WHERE e.event_id = ?", (event_id,)).fetchone()
    if event is None:
        abort(404)

    leader = g.user
    participants = []
    if event["team_size_max"] > 1:
        participants = db.execute(
            """SELECT user_id, name FROM users
               WHERE role = 'participant' AND user_id <> ?
               ORDER BY name COLLATE NOCASE, user_id""",
            (leader["user_id"],),
        ).fetchall()

    return render_template(
        "module_b/detail.html",
        event=event,
        filters=_catalogue_filters(),
        leader=leader,
        participants=participants,
        teammate_slots=teammate_slots,
        team_name=team_name,
        registration_error=error,
    )


@module_b_bp.route("/events/<event_id>")
@login_required
@role_required("participant")
def detail(event_id):
    """Show event details and current availability."""
    return _render_detail(event_id)


@module_b_bp.route("/events/<event_id>/register", methods=["POST"])
@login_required
@role_required("participant")
def register(event_id):
    """Register the logged-in participant and their team."""
    leader_id = g.user["user_id"]
    teammate_slots = [value.strip() for value in request.form.getlist("teammate_ids")]
    teammate_ids = [user_id for user_id in teammate_slots if user_id]
    member_ids = [leader_id, *teammate_ids]
    team_name = request.form.get("team_name", "").strip()

    ok, result = rules.register_team(get_db(), event_id, leader_id, member_ids, team_name)
    if ok:
        flash(f"Registration confirmed. Your ticket ID is {result}.", "success")
        return redirect(url_for("module_a.my_registrations"), code=303)

    return _render_detail(
        event_id, teammate_slots=teammate_slots, team_name=team_name, error=result
    ), 422
