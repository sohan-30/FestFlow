# OWNER: B
from flask import abort, flash, redirect, render_template, request, url_for

from core.auth import role_required
from core.db import get_db

from . import events_bp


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


@events_bp.route("/events")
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
        "events/catalogue.html", events=events, days=days, categories=categories, filters=filters
    )


@events_bp.route("/events/<event_id>")
@role_required("participant")
def detail(event_id):
    """Show event details and current availability."""
    event = get_db().execute(EVENTS_WITH_SEATS + " WHERE e.event_id = ?", (event_id,)).fetchone()
    if event is None:
        abort(404)
    return render_template("events/detail.html", event=event, filters=_catalogue_filters())


@events_bp.route("/events/<event_id>/register", methods=["POST"])
@role_required("participant")
def register(event_id):
    """STUB (owner B): register the logged-in participant (leader) and their team."""
    # TODO – owner B:
    #   member_ids = leader + IDs from the form (deduplicated);
    #   ok, result = rules.register_team(get_db(), event_id, leader_id, member_ids, team_name)
    #   on success flash the ticket ID (result) and redirect to auth.my_registrations;
    #   on failure flash result as 'danger' and redirect back to events.detail.
    flash("TODO – owner B: registration is not implemented yet.", "info")
    return redirect(url_for("events.detail", event_id=event_id))
