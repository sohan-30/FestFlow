# OWNER: C
import csv
import io
import json
import os
import re
from datetime import datetime

from flask import Response, abort, flash, jsonify, redirect, render_template, request, url_for

import core.llm as core_llm
from core.auth import current_user, role_required
from core.db import get_db
from core.llm import call_llm, parse_json_reply

from . import organiser_bp

DEFAULT_AI_WRITER_MODEL = "gemini-3.5-flash-lite"

COMMON_CATEGORIES = [
    "Technical",
    "Cultural",
    "Gaming",
    "Workshop",
    "Entrepreneurship",
    "Fun",
    "Sports",
]


def _next_event_id(conn):
    """Generate the next sequential event ID (EV01, ..., EV16, EV17, ...)."""
    rows = conn.execute("SELECT event_id FROM events").fetchall()
    max_num = 0
    for row in rows:
        match = re.fullmatch(r"EV(\d+)", (row["event_id"] or "").strip().upper())
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"EV{max_num + 1:02d}"


def _parse_time_hhmm(raw_value):
    """Parse H:MM or HH:MM (24h) and return zero-padded HH:MM, or None if invalid."""
    text = (raw_value or "").strip()
    if not re.fullmatch(r"\d{1,2}:\d{2}", text):
        return None
    try:
        parsed = datetime.strptime(text, "%H:%M")
    except ValueError:
        return None
    return parsed.strftime("%H:%M")


def _parse_int(raw_value):
    """Parse an integer string strictly, or return None if invalid."""
    text = (raw_value or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _validate_event_form(form, seats_taken=0):
    """Validate create/edit event form data.

    Returns: (cleaned_dict_or_None, form_data_dict, errors_list)
    """
    form_data = {
        "event_name": (form.get("event_name") or "").strip(),
        "category": (form.get("category") or "").strip(),
        "date": (form.get("date") or "").strip(),
        "start_time": (form.get("start_time") or "").strip(),
        "end_time": (form.get("end_time") or "").strip(),
        "venue": (form.get("venue") or "").strip(),
        "capacity": (form.get("capacity") or "").strip(),
        "team_size_min": (form.get("team_size_min") or "1").strip(),
        "team_size_max": (form.get("team_size_max") or "1").strip(),
        "fee_inr": (form.get("fee_inr") or "0").strip(),
        "description": (form.get("description") or "").strip(),
        "social_post": (form.get("social_post") or "").strip(),
    }

    errors = []
    if not form_data["event_name"]:
        errors.append("Event name is required.")
    if not form_data["category"]:
        errors.append("Category is required.")

    valid_date = None
    if not form_data["date"]:
        errors.append("Date is required.")
    else:
        try:
            datetime.strptime(form_data["date"], "%Y-%m-%d")
            valid_date = form_data["date"]
        except ValueError:
            errors.append("Date must be in YYYY-MM-DD format.")

    start_hhmm = _parse_time_hhmm(form_data["start_time"])
    end_hhmm = _parse_time_hhmm(form_data["end_time"])
    if start_hhmm is None:
        errors.append("Start time must be a valid 24-hour time (HH:MM).")
    else:
        form_data["start_time"] = start_hhmm
    if end_hhmm is None:
        errors.append("End time must be a valid 24-hour time (HH:MM).")
    else:
        form_data["end_time"] = end_hhmm
    if start_hhmm and end_hhmm and end_hhmm <= start_hhmm:
        errors.append("End time must be after start time.")

    capacity = _parse_int(form_data["capacity"])
    if capacity is None or capacity <= 0:
        errors.append("Capacity must be a positive whole number.")
    elif seats_taken and capacity < seats_taken:
        errors.append(
            f"Capacity ({capacity}) cannot be reduced below seats already taken ({seats_taken})."
        )

    team_min = _parse_int(form_data["team_size_min"])
    team_max = _parse_int(form_data["team_size_max"])
    if team_min is None or team_min < 1:
        errors.append("Minimum team size must be at least 1.")
    if team_max is None or team_max < 1:
        errors.append("Maximum team size must be at least 1.")
    if team_min is not None and team_max is not None and team_min > team_max:
        errors.append("Minimum team size cannot exceed maximum team size.")

    fee_inr = _parse_int(form_data["fee_inr"])
    if fee_inr is None or fee_inr < 0:
        errors.append("Fee (INR) must be 0 or a positive whole number.")

    if errors:
        return None, form_data, errors

    cleaned = {
        "event_name": form_data["event_name"],
        "category": form_data["category"],
        "date": valid_date,
        "start_time": start_hhmm,
        "end_time": end_hhmm,
        "venue": form_data["venue"] or None,
        "capacity": capacity,
        "team_size_min": team_min,
        "team_size_max": team_max,
        "fee_inr": fee_inr,
        "description": form_data["description"] or None,
        "social_post": form_data["social_post"] or None,
    }
    return cleaned, form_data, []


def _build_ai_prompt(payload):
    """Construct the AI event writer prompt from form details and bullet points."""
    bullets = (payload.get("bullets") or payload.get("bullet_points") or "").strip()
    details = [
        ("Event name", (payload.get("event_name") or "").strip()),
        ("Category", (payload.get("category") or "").strip()),
        ("Date", (payload.get("date") or "").strip()),
        ("Start time", (payload.get("start_time") or "").strip()),
        ("End time", (payload.get("end_time") or "").strip()),
        ("Venue", (payload.get("venue") or "").strip()),
        ("Capacity", str(payload.get("capacity") or "").strip()),
        ("Team size min", str(payload.get("team_size_min") or "").strip()),
        ("Team size max", str(payload.get("team_size_max") or "").strip()),
        ("Fee (INR)", str(payload.get("fee_inr") or "").strip()),
    ]
    detail_lines = "\n".join(f"- {label}: {val}" for label, val in details if val)

    return (
        "You are an event copywriter for FestFlow, a college campus fest.\n"
        "Using ONLY the details and organiser bullet points below (do not invent dates, "
        "venues, fees, or prizes that are not provided), write:\n"
        '1. "description": an engaging 2-4 sentence event description (40-80 words) for the event catalogue.\n'
        '2. "social_post": a short, energetic social-media post (1-2 sentences plus 2-3 relevant hashtags, <= 240 characters).\n\n'
        "Respond ONLY with a single raw JSON object (no markdown fences, no extra commentary) "
        'using these exact keys:\n{"description": "...", "social_post": "..."}\n\n'
        f"Event details:\n{detail_lines or '- (not specified yet)'}\n\n"
        f"Organiser bullet points:\n{bullets or '- (none provided)'}"
    )


def _extract_ai_content(reply_text):
    """Parse and strictly validate AI writer JSON output.

    Returns: (True, {"description": str, "social_post": str}, None)
             or (False, None, user_facing_error)
    """
    ok, data = parse_json_reply(reply_text)
    if not ok and isinstance(reply_text, str):
        # Fallback if the model included prose around a fenced block or JSON object.
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", reply_text, re.DOTALL | re.IGNORECASE)
        candidate = fenced.group(1) if fenced else None
        if candidate is None:
            start = reply_text.find("{")
            end = reply_text.rfind("}")
            if start != -1 and end > start:
                candidate = reply_text[start : end + 1]
        if candidate:
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    ok, data = True, parsed
            except json.JSONDecodeError:
                pass

    if not ok:
        return False, None, data

    description = data.get("description")
    social_post = data.get("social_post")
    if not isinstance(description, str) or not isinstance(social_post, str):
        return (
            False,
            None,
            "The AI reply did not contain valid text for 'description' and 'social_post'. Please try again.",
        )

    description = description.strip()
    social_post = social_post.strip()
    if not description or not social_post:
        return (
            False,
            None,
            "The AI reply returned an empty description or social post. Please try again.",
        )

    return True, {"description": description, "social_post": social_post}, None


@organiser_bp.route("/organiser")
@role_required("organiser")
def dashboard():
    """Organiser overview of all events, seat counts, attendance, and Chart.js breakdown."""
    db = get_db()
    rows = db.execute(
        """SELECT
               e.event_id,
               e.event_name,
               e.category,
               e.date,
               e.start_time,
               e.end_time,
               e.venue,
               e.team_size_min,
               e.team_size_max,
               e.fee_inr,
               es.capacity,
               es.seats_taken,
               es.seats_left,
               COALESCE(reg.total_registrations, 0) AS total_registrations,
               COALESCE(reg.checked_in_count, 0) AS checked_in_count
           FROM events e
           JOIN event_seats es ON es.event_id = e.event_id
           LEFT JOIN (
               SELECT
                   event_id,
                   COUNT(CASE WHEN status = 'confirmed' THEN 1 END) AS total_registrations,
                   COUNT(CASE WHEN status = 'confirmed' AND checked_in_at IS NOT NULL THEN 1 END) AS checked_in_count
               FROM registrations
               GROUP BY event_id
           ) reg ON reg.event_id = e.event_id
           ORDER BY e.date, e.start_time, e.event_id"""
    ).fetchall()

    events = [dict(r) for r in rows]
    summary = {
        "total_events": len(events),
        "total_capacity": sum(ev["capacity"] for ev in events),
        "total_seats_taken": sum(ev["seats_taken"] for ev in events),
        "total_seats_left": sum(ev["seats_left"] for ev in events),
        "total_registrations": sum(ev["total_registrations"] for ev in events),
        "total_checked_in": sum(ev["checked_in_count"] for ev in events),
    }
    chart_data = {
        "labels": [f"{ev['event_id']} · {ev['event_name']}" for ev in events],
        "seats_taken": [ev["seats_taken"] for ev in events],
        "seats_left": [ev["seats_left"] for ev in events],
        "capacity": [ev["capacity"] for ev in events],
    }
    return render_template(
        "organiser/dashboard.html",
        events=events,
        summary=summary,
        chart_data=chart_data,
    )


@organiser_bp.route("/organiser/events/new", methods=["GET", "POST"])
@role_required("organiser")
def new_event():
    """Create a new fest event."""
    if request.method == "POST":
        cleaned, form_data, errors = _validate_event_form(request.form)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "organiser/event_form.html",
                event_id=None,
                form_data=form_data,
                seats_taken=0,
                categories=COMMON_CATEGORIES,
            )

        db = get_db()
        user = current_user()
        try:
            db.execute("BEGIN IMMEDIATE")
            event_id = _next_event_id(db)
            db.execute(
                """INSERT INTO events (
                       event_id, event_name, category, date, start_time, end_time,
                       venue, capacity, team_size_min, team_size_max, fee_inr,
                       description, social_post, created_by
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event_id,
                    cleaned["event_name"],
                    cleaned["category"],
                    cleaned["date"],
                    cleaned["start_time"],
                    cleaned["end_time"],
                    cleaned["venue"],
                    cleaned["capacity"],
                    cleaned["team_size_min"],
                    cleaned["team_size_max"],
                    cleaned["fee_inr"],
                    cleaned["description"],
                    cleaned["social_post"],
                    user["user_id"],
                ),
            )
            db.commit()
        except Exception:
            db.rollback()
            raise

        flash(f"Created event {event_id}: {cleaned['event_name']}.", "success")
        return redirect(url_for("organiser.dashboard"))

    default_data = {
        "event_name": "",
        "category": "",
        "date": "",
        "start_time": "",
        "end_time": "",
        "venue": "",
        "capacity": "30",
        "team_size_min": "1",
        "team_size_max": "1",
        "fee_inr": "0",
        "description": "",
        "social_post": "",
    }
    return render_template(
        "organiser/event_form.html",
        event_id=None,
        form_data=default_data,
        seats_taken=0,
        categories=COMMON_CATEGORIES,
    )


@organiser_bp.route("/organiser/events/<event_id>/edit", methods=["GET", "POST"])
@role_required("organiser")
def edit_event(event_id):
    """Edit an existing fest event, enforcing capacity >= seats_taken."""
    db = get_db()
    event = db.execute(
        """SELECT e.*, COALESCE(es.seats_taken, 0) AS seats_taken
           FROM events e
           LEFT JOIN event_seats es ON es.event_id = e.event_id
           WHERE e.event_id = ?""",
        (event_id,),
    ).fetchone()
    if event is None:
        abort(404)

    seats_taken = event["seats_taken"]

    if request.method == "POST":
        cleaned, form_data, errors = _validate_event_form(request.form, seats_taken=seats_taken)
        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "organiser/event_form.html",
                event_id=event["event_id"],
                form_data=form_data,
                seats_taken=seats_taken,
                categories=COMMON_CATEGORIES,
            )

        db.execute(
            """UPDATE events
               SET event_name = ?, category = ?, date = ?, start_time = ?, end_time = ?,
                   venue = ?, capacity = ?, team_size_min = ?, team_size_max = ?,
                   fee_inr = ?, description = ?, social_post = ?
               WHERE event_id = ?""",
            (
                cleaned["event_name"],
                cleaned["category"],
                cleaned["date"],
                cleaned["start_time"],
                cleaned["end_time"],
                cleaned["venue"],
                cleaned["capacity"],
                cleaned["team_size_min"],
                cleaned["team_size_max"],
                cleaned["fee_inr"],
                cleaned["description"],
                cleaned["social_post"],
                event["event_id"],
            ),
        )
        db.commit()
        flash(f"Updated event {event['event_id']}: {cleaned['event_name']}.", "success")
        return redirect(url_for("organiser.dashboard"))

    form_data = {
        "event_name": event["event_name"] or "",
        "category": event["category"] or "",
        "date": event["date"] or "",
        "start_time": event["start_time"] or "",
        "end_time": event["end_time"] or "",
        "venue": event["venue"] or "",
        "capacity": str(event["capacity"]),
        "team_size_min": str(event["team_size_min"]),
        "team_size_max": str(event["team_size_max"]),
        "fee_inr": str(event["fee_inr"]),
        "description": event["description"] or "",
        "social_post": event["social_post"] or "",
    }
    return render_template(
        "organiser/event_form.html",
        event_id=event["event_id"],
        form_data=form_data,
        seats_taken=seats_taken,
        categories=COMMON_CATEGORIES,
    )


@organiser_bp.route("/organiser/events/<event_id>/export.csv")
@role_required("organiser")
def export_csv(event_id):
    """Download one event's registrations (one row per member) as CSV."""
    db = get_db()
    event = db.execute(
        "SELECT event_id FROM events WHERE event_id = ?", (event_id,)
    ).fetchone()
    if event is None:
        abort(404)

    rows = db.execute(
        """SELECT
               r.registration_id,
               COALESCE(r.team_name, '') AS team_name,
               u.user_id,
               u.name,
               COALESCE(u.email, '') AS email,
               r.status,
               COALESCE(r.checked_in_at, '') AS checked_in_at
           FROM registrations r
           JOIN registration_members rm ON rm.registration_id = r.registration_id
           JOIN users u ON u.user_id = rm.user_id
           WHERE r.event_id = ?
           ORDER BY r.registration_id,
                    CASE WHEN rm.user_id = r.user_id THEN 0 ELSE 1 END,
                    u.user_id""",
        (event["event_id"],),
    ).fetchall()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["registration_id", "team_name", "user_id", "name", "email", "status", "checked_in_at"]
    )
    for row in rows:
        writer.writerow(
            [
                row["registration_id"],
                row["team_name"],
                row["user_id"],
                row["name"],
                row["email"],
                row["status"],
                row["checked_in_at"],
            ]
        )

    safe_id = event["event_id"]
    return Response(
        buffer.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={safe_id}_registrations.csv"},
    )


def _call_ai_writer(prompt):
    """Invoke call_llm() using LLM_MODEL env var or DEFAULT_AI_WRITER_MODEL without modifying core/llm.py."""
    target_model = (
        os.getenv("LLM_MODEL", DEFAULT_AI_WRITER_MODEL) or ""
    ).strip() or DEFAULT_AI_WRITER_MODEL
    had_env = "LLM_MODEL" in os.environ
    prev_env = os.environ.get("LLM_MODEL")
    prev_default = core_llm.DEFAULT_MODEL
    try:
        os.environ["LLM_MODEL"] = target_model
        core_llm.DEFAULT_MODEL = target_model
        return call_llm(prompt)
    finally:
        core_llm.DEFAULT_MODEL = prev_default
        if had_env:
            os.environ["LLM_MODEL"] = prev_env
        else:
            os.environ.pop("LLM_MODEL", None)


@organiser_bp.route("/organiser/ai-write", methods=["POST"])
@role_required("organiser")
def ai_write():
    """AI event writer: generate description and social_post JSON from bullet points and fields."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(ok=False, error="Invalid JSON payload.")

    bullets = (payload.get("bullets") or payload.get("bullet_points") or "").strip()
    event_name = (payload.get("event_name") or "").strip()
    if not bullets and not event_name:
        return jsonify(
            ok=False,
            error="Please enter 3–4 bullet points (or an event name) before generating.",
        )

    prompt = _build_ai_prompt(payload)
    ok, reply_or_error = _call_ai_writer(prompt)
    if not ok:
        return jsonify(ok=False, error=reply_or_error)

    valid, content, error_msg = _extract_ai_content(reply_or_error)
    if not valid:
        return jsonify(ok=False, error=error_msg)

    return jsonify(
        ok=True,
        description=content["description"],
        social_post=content["social_post"],
    )
