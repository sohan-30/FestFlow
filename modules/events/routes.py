# OWNER: B
from flask import flash, redirect, render_template, request, url_for

from core.auth import role_required

from . import events_bp


@events_bp.route("/events")
@role_required("participant")
def catalogue():
    """STUB (owner B): browsable, filterable event list.

    Query string: ?q=<text>&day=<YYYY-MM-DD>&category=<name>&available=1
    """
    # TODO – owner B:
    #   SELECT events JOIN event_seats (the ONLY source of seat counts), apply the filters:
    #   q = name/venue contains, day = exact date, category = exact, available=1 -> seats_left > 0.
    #   Order by date, start_time. Each card links to events.detail.
    filters = {
        "q": request.args.get("q", ""),
        "day": request.args.get("day", ""),
        "category": request.args.get("category", ""),
        "available": request.args.get("available", ""),
    }
    return render_template("events/catalogue.html", filters=filters)


@events_bp.route("/events/<event_id>")
@role_required("participant")
def detail(event_id):
    """STUB (owner B): one event's details, seats left and the registration form."""
    # TODO – owner B:
    #   Load the event + event_seats row (404 if missing). Show the form: team_name and
    #   member IDs when team_size_max > 1; solo events just need a Register button.
    #   Warn about clashes using rules.find_clashes().
    return render_template("events/detail.html", event_id=event_id)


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
