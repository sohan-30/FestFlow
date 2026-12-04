# OWNER: B
"""Registration business rules. Successful checks return (True, "")."""
import re
import sqlite3


def check_team_size(event, member_ids):
    """Is the team size allowed for this event?"""
    minimum = event["team_size_min"]
    maximum = event["team_size_max"]
    if minimum <= len(member_ids) <= maximum:
        return True, ""
    if minimum == maximum:
        return False, f"This event requires exactly {minimum} participant(s)."
    return False, f"This event requires between {minimum} and {maximum} participants."


def check_members_valid(conn, member_ids):
    """Are the trimmed member IDs unique and valid participant IDs?"""
    seen = set()
    for member_id in member_ids:
        if member_id in seen:
            return False, f"Participant ID {member_id!r} appears more than once."
        seen.add(member_id)

    for member_id in member_ids:
        if not member_id:
            return False, "Every team member needs a participant ID."
        participant = conn.execute(
            "SELECT 1 FROM users WHERE user_id = ? AND role = 'participant'",
            (member_id,),
        ).fetchone()
        if participant is None:
            return False, f"{member_id!r} is not a valid participant ID."
    return True, ""


def check_not_already_registered(conn, event_id, member_ids):
    """Check that no member has a confirmed booking for the event."""
    for member_id in member_ids:
        booking = conn.execute(
            """SELECT 1
               FROM registrations AS r
               LEFT JOIN registration_members AS rm
                 ON rm.registration_id = r.registration_id AND rm.user_id = ?
               WHERE r.event_id = ? AND r.status = 'confirmed'
                 AND (r.user_id = ? OR rm.user_id IS NOT NULL)
               LIMIT 1""",
            (member_id, event_id, member_id),
        ).fetchone()
        if booking is not None:
            return False, f"{member_id} already has a confirmed booking for this event."
    return True, ""


def check_capacity(conn, event_id, n):
    """Are there at least n seats left?"""
    row = conn.execute(
        "SELECT seats_left FROM event_seats WHERE event_id = ?", (event_id,)
    ).fetchone()
    if row is None:
        return False, "Event not found."
    seats_left = row[0]
    if seats_left >= n:
        return True, ""
    if seats_left <= 0:
        return False, "This event is full. No seats are left."
    return False, f"This booking needs {n} seats, but the event has only {seats_left} available."


def find_clashes(conn, user_id, event):
    """Return confirmed events overlapping `event`, ordered by start time.

    Each row has event_id, event_name, date, start_time and end_time.
    The proposed event supplies date, start_time and end_time.
    """
    return conn.execute(
        """SELECT DISTINCT e.event_id, e.event_name, e.date, e.start_time, e.end_time
           FROM registrations AS r
           JOIN events AS e ON e.event_id = r.event_id
           LEFT JOIN registration_members AS rm
             ON rm.registration_id = r.registration_id AND rm.user_id = ?
           WHERE r.status = 'confirmed' AND (r.user_id = ? OR rm.user_id IS NOT NULL)
             AND e.date = ? AND e.start_time < ? AND ? < e.end_time
           ORDER BY e.start_time, e.end_time, e.event_id""",
        (user_id, user_id, event["date"], event["end_time"], event["start_time"]),
    ).fetchall()


def _next_ticket_id(conn):
    numbers = (
        int(ticket_id[1:])
        for (ticket_id,) in conn.execute("SELECT registration_id FROM registrations")
        if isinstance(ticket_id, str) and re.fullmatch(r"R[0-9]+", ticket_id)
    )
    return f"R{max(numbers, default=0) + 1:03d}"


def register_team(conn, event_id, leader_id, member_ids, team_name):
    """Validate and save a booking using a connection with no active transaction.

    Returns: (True, registration_id) on success, or (False, error message).
    """
    leader_id = leader_id.strip()
    member_ids = [member_id.strip() for member_id in member_ids]
    team_name = (team_name or "").strip() or None

    try:
        conn.execute("BEGIN IMMEDIATE")
    except sqlite3.Error:
        return False, "Could not start the registration. Please try again."

    try:
        event = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if event is None:
            return False, "Event not found."
        if leader_id not in member_ids:
            return False, f"The roster must include the leader ({leader_id})."

        ok, message = check_members_valid(conn, member_ids)
        if not ok:
            return False, message
        ok, message = check_team_size(event, member_ids)
        if not ok:
            return False, message
        ok, message = check_not_already_registered(conn, event_id, member_ids)
        if not ok:
            return False, message
        ok, message = check_capacity(conn, event_id, len(member_ids))
        if not ok:
            return False, message

        for member_id in member_ids:
            clashes = find_clashes(conn, member_id, event)
            if clashes:
                return False, f"{member_id} has a schedule clash with {clashes[0]['event_name']}."

        ticket_id = _next_ticket_id(conn)
        conn.execute(
            """INSERT INTO registrations
                 (registration_id, event_id, user_id, team_name, registered_on, status)
               VALUES (?, ?, ?, ?, CURRENT_DATE, 'confirmed')""",
            (ticket_id, event_id, leader_id, team_name),
        )
        conn.executemany(
            "INSERT INTO registration_members (registration_id, user_id) VALUES (?, ?)",
            [(ticket_id, member_id) for member_id in member_ids],
        )
        conn.commit()
        return True, ticket_id
    except sqlite3.Error:
        return False, "Could not save the registration. Please try again."
    finally:
        if conn.in_transaction:
            conn.rollback()
