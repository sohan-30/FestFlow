# OWNER: C
from flask import flash, jsonify, redirect, render_template, request, url_for

from core.auth import role_required

from . import organiser_bp


@organiser_bp.route("/organiser")
@role_required("organiser")
def dashboard():
    """STUB (owner C): organiser overview of all events and registrations."""
    # TODO – owner C:
    #   Table of events JOIN event_seats (capacity, seats_taken, seats_left), attendance
    #   (checked-in count), links to edit_event and export_csv; a Chart.js chart of seats per event.
    return render_template("organiser/dashboard.html")


@organiser_bp.route("/organiser/events/new", methods=["GET", "POST"])
@role_required("organiser")
def new_event():
    """STUB (owner C): create an event."""
    # TODO – owner C:
    #   On POST validate fields (end_time > start_time, capacity > 0, 1 <= min <= max, fee >= 0),
    #   new event_id continues EV16, EV17, ...; created_by = current user; INSERT; redirect to dashboard.
    if request.method == "POST":
        flash("TODO – owner C: creating events is not implemented yet.", "info")
    return render_template("organiser/event_form.html", event_id=None)


@organiser_bp.route("/organiser/events/<event_id>/edit", methods=["GET", "POST"])
@role_required("organiser")
def edit_event(event_id):
    """STUB (owner C): edit an existing event."""
    # TODO – owner C:
    #   GET: load the event (404 if missing) into the form. POST: same validation as new_event,
    #   plus capacity may not drop below seats_taken (from event_seats); UPDATE; redirect to dashboard.
    if request.method == "POST":
        flash(f"TODO – owner C: editing {event_id} is not implemented yet.", "info")
    return render_template("organiser/event_form.html", event_id=event_id)


@organiser_bp.route("/organiser/events/<event_id>/export.csv")
@role_required("organiser")
def export_csv(event_id):
    """STUB (owner C): download the event's registrations as CSV."""
    # TODO – owner C:
    #   One row per registration member: registration_id, team_name, user_id, name, email,
    #   status, checked_in_at. Return a text/csv Response with
    #   Content-Disposition: attachment; filename=<event_id>_registrations.csv
    flash(f"TODO – owner C: CSV export for {event_id} is not implemented yet.", "info")
    return redirect(url_for("organiser.dashboard"))


@organiser_bp.route("/organiser/ai-write", methods=["POST"])
@role_required("organiser")
def ai_write():
    """STUB (owner C): AI event writer.

    JSON in:  event fields, e.g. {"event_name", "category", "date", "start_time", "end_time", "venue", ...}
    JSON out: {"ok": true, "description": "...", "social_post": "..."}  or  {"ok": false, "error": "..."}
    """
    # TODO – owner C:
    #   Build the prompt from PROMPTS.md "AI event writer prompt", asking for a JSON reply;
    #   ok, text = core.llm.call_llm(prompt); ok, data = core.llm.parse_json_reply(text).
    return jsonify(ok=False, error="TODO – owner C: the AI event writer is not implemented yet.")
