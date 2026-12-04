"""Module A business logic: My Registrations, cancel, FestBot. No Flask request objects in here
except the FestBot throttle, which needs the user's session."""
import json
import time
from datetime import datetime

from flask import session

from shared.db import transaction
from shared.llm import call_llm
from shared.queries import events_with_seats

# ---------------------------------------------------------------- My Registrations

def my_registrations(conn, user_id):
    """Every registration the user belongs to (as leader or team member), confirmed first."""
    return conn.execute(
        """SELECT r.registration_id, r.team_name, r.status, r.checked_in_at,
                  e.event_id, e.event_name, e.category, e.date, e.start_time, e.end_time, e.venue,
                  r.user_id            AS leader_id,
                  leader.name          AS leader_name,
                  (r.user_id = ?)      AS is_leader,
                  (SELECT GROUP_CONCAT(u.name, ', ')
                     FROM registration_members m2 JOIN users u ON u.user_id = m2.user_id
                    WHERE m2.registration_id = r.registration_id) AS member_names,
                  (SELECT COUNT(*) FROM registration_members m3
                    WHERE m3.registration_id = r.registration_id) AS member_count
             FROM registration_members me
             JOIN registrations r  ON r.registration_id = me.registration_id
             JOIN events e         ON e.event_id = r.event_id
             JOIN users leader     ON leader.user_id = r.user_id
            WHERE me.user_id = ?
            ORDER BY (r.status = 'confirmed') DESC, e.date, e.start_time""",
        (user_id, user_id),
    ).fetchall()


def cancel_registration(conn, registration_id, user_id):
    """Cancel a registration the user leads. Returns (ok, message, http_status).

    Cancelling is an UPDATE to status='cancelled', never a DELETE: history is kept and the
    event_seats view stops counting the members, so the seats come back automatically.
    """
    with transaction(conn):
        reg = conn.execute(
            """SELECT r.registration_id, r.user_id, r.status, r.checked_in_at,
                      e.event_name, leader.name AS leader_name
                 FROM registrations r
                 JOIN events e      ON e.event_id = r.event_id
                 JOIN users leader  ON leader.user_id = r.user_id
                WHERE r.registration_id = ?""",
            (registration_id,),
        ).fetchone()
        if reg is None:
            return False, f"Ticket {registration_id} not found.", 404

        if reg["user_id"] != user_id:
            is_member = conn.execute(
                "SELECT 1 FROM registration_members WHERE registration_id = ? AND user_id = ?",
                (registration_id, user_id),
            ).fetchone()
            if is_member:
                return (False, f"Only the team leader ({reg['leader_name']}) can cancel "
                               "this team registration.", 403)
            return False, "You can only cancel your own registrations.", 403

        if reg["status"] == "cancelled":
            return False, "This registration is already cancelled.", 409
        if reg["checked_in_at"]:
            return False, "Already checked in — it can no longer be cancelled.", 409

        # The WHERE clause repeats every rule, so the UPDATE itself can never cancel the wrong thing.
        cur = conn.execute(
            """UPDATE registrations SET status = 'cancelled'
                WHERE registration_id = ? AND user_id = ?
                  AND status = 'confirmed' AND checked_in_at IS NULL""",
            (registration_id, user_id),
        )
        if cur.rowcount != 1:
            return False, "This registration could not be cancelled. Please refresh and try again.", 409

        seats = conn.execute(
            "SELECT COUNT(*) FROM registration_members WHERE registration_id = ?", (registration_id,)
        ).fetchone()[0]
        return True, f"Cancelled {registration_id} — {seats} seat(s) freed for {reg['event_name']}.", 200


# ---------------------------------------------------------------- FestBot

FESTBOT_SYSTEM_PROMPT = (
    "You are FestBot, the assistant for the FestFlow campus fest (12–14 Feb 2027). Answer ONLY "
    "from the JSON data provided. Copy seat counts, times and fees exactly from the data; never "
    "estimate. Write seat counts as digits followed by \"seats left\", e.g. \"49 seats left\" "
    "(never spell numbers out). If the answer is not in "
    "the data, say so and suggest the Event Catalogue. Only if the user asks to register or cancel, "
    "say they must do it themselves on the event page or My Registrations. "
    "Keep answers under 120 words; use a short bullet list when listing events."
)
QUESTION_MIN, QUESTION_MAX = 3, 300
THROTTLE_SECONDS = 3


def _day_label(iso_date):
    """'2027-02-13' -> 'Sat 13 Feb'."""
    d = datetime.strptime(iso_date, "%Y-%m-%d")
    return f"{d:%a} {d.day} {d:%b}"


def part_of_day(start):
    """'HH:MM' start time -> 'morning' (before 12:00), 'afternoon' (before 17:00) or 'evening'.
    Zero-padded times compare correctly as text."""
    if start < "12:00":
        return "morning"
    if start < "17:00":
        return "afternoon"
    return "evening"


def _team_size(event):
    lo, hi = event["team_size_min"], event["team_size_max"]
    if hi == 1:
        return "solo"
    return str(lo) if lo == hi else f"{lo}–{hi}"


def build_festbot_context(conn, user_id, now):
    """Live data sent with every question: all events with current seats + the user's schedule."""
    events = [
        {
            "id": e["event_id"],
            "name": e["event_name"],
            "category": e["category"],
            "date": e["date"],
            "day": _day_label(e["date"]),
            "start": e["start_time"],
            "end": e["end_time"],
            "part_of_day": part_of_day(e["start_time"]),
            "venue": e["venue"],
            "seats_left": e["seats_left"],
            "capacity": e["capacity"],
            "team_size": _team_size(e),
            "fee_inr": e["fee_inr"],
        }
        for e in events_with_seats(conn)
    ]
    my_events = [
        {"event_id": r["event_id"], "date": r["date"], "start": r["start_time"], "end": r["end_time"]}
        for r in conn.execute(
            """SELECT e.event_id, e.date, e.start_time, e.end_time
                 FROM registration_members m
                 JOIN registrations r ON r.registration_id = m.registration_id AND r.status = 'confirmed'
                 JOIN events e        ON e.event_id = r.event_id
                WHERE m.user_id = ?
                ORDER BY e.date, e.start_time""",
            (user_id,),
        )
    ]
    return {
        "current_time": now.strftime("%Y-%m-%d %H:%M"),
        "events": events,
        "my_confirmed_registrations": my_events,
    }


def festbot_answer(conn, user, question):
    """Answer one participant question from live data.

    Returns {"ok": True, "answer", "provider", "data_as_of"} or {"ok": False, "error"},
    plus "status" (HTTP code) for the route to use.
    """
    question = (question or "").strip()
    if len(question) < QUESTION_MIN:
        return {"ok": False, "error": "Please type a question (at least 3 characters).", "status": 400}
    if len(question) > QUESTION_MAX:
        return {"ok": False, "error": f"Please keep your question under {QUESTION_MAX} characters.",
                "status": 400}

    last = session.get("festbot_last_ask", 0)
    if time.time() - last < THROTTLE_SECONDS:
        return {"ok": False, "error": "Please wait a moment before asking again.", "status": 429}
    session["festbot_last_ask"] = time.time()

    now = datetime.now()
    context = build_festbot_context(conn, user["user_id"], now)
    prompt = (
        f"Question from {user['name']}: {question}\n\n"
        f"DATA (JSON, live at {now:%H:%M:%S}):\n"
        f"{json.dumps(context, ensure_ascii=False, separators=(',', ':'))}"
    )
    result = call_llm(prompt, system=FESTBOT_SYSTEM_PROMPT, max_tokens=1024)
    if not result["ok"]:
        return {"ok": False, "error": result["error"], "status": 503}
    return {
        "ok": True,
        "answer": result["text"],
        "provider": result["provider"],
        "data_as_of": now.strftime("%H:%M:%S"),
        "status": 200,
    }
