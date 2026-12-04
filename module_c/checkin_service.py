# OWNER: C
"""Check-in business logic."""
from datetime import datetime


def check_in(conn, registration_id, organiser_id):
    """Mark a ticket as checked in.

    Returns: (True, success message) or (False, reason: unknown ticket / cancelled / already checked in).
    """
    ticket_id = (registration_id or "").strip().upper()
    if not ticket_id:
        return False, "Please enter a ticket ID."

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        """UPDATE registrations
           SET checked_in_at = ?, checked_in_by = ?
           WHERE registration_id = ? AND status = 'confirmed' AND checked_in_at IS NULL""",
        (now_str, organiser_id, ticket_id),
    )
    if cur.rowcount == 1:
        conn.commit()
        details = conn.execute(
            """SELECT e.event_name, u.name AS leader_name, r.team_name
               FROM registrations r
               JOIN events e ON e.event_id = r.event_id
               JOIN users u ON u.user_id = r.user_id
               WHERE r.registration_id = ?""",
            (ticket_id,),
        ).fetchone()
        if details:
            who = (
                f"{details['team_name']} (lead: {details['leader_name']})"
                if details["team_name"]
                else details["leader_name"]
            )
            return True, f"Checked in {ticket_id} — {details['event_name']} ({who})."
        return True, f"Checked in {ticket_id}."

    row = conn.execute(
        "SELECT registration_id, status, checked_in_at FROM registrations WHERE registration_id = ?",
        (ticket_id,),
    ).fetchone()
    if row is None:
        return False, f"Invalid ticket ID '{ticket_id}': no matching registration found."
    if row["status"] != "confirmed":
        return False, f"Ticket '{ticket_id}' is {row['status']} and cannot be checked in."
    if row["checked_in_at"] is not None:
        return False, f"Ticket '{ticket_id}' is already checked in (at {row['checked_in_at']})."
    return False, f"Could not check in ticket '{ticket_id}'."


def attendance_count(conn):
    """Number of confirmed registrations checked in so far.

    Returns: int
    """
    row = conn.execute(
        "SELECT COUNT(*) FROM registrations WHERE checked_in_at IS NOT NULL AND status = 'confirmed'"
    ).fetchone()
    return int(row[0]) if row else 0


def total_confirmed_count(conn):
    """Total number of confirmed registrations across all events."""
    row = conn.execute(
        "SELECT COUNT(*) FROM registrations WHERE status = 'confirmed'"
    ).fetchone()
    return int(row[0]) if row else 0


def recent_check_ins(conn, limit=15):
    """Return the most recently checked-in confirmed registrations."""
    rows = conn.execute(
        """SELECT
               r.registration_id,
               r.event_id,
               e.event_name,
               r.team_name,
               u.name AS leader_name,
               r.checked_in_at,
               org.name AS checked_in_by_name
           FROM registrations r
           JOIN events e ON e.event_id = r.event_id
           JOIN users u ON u.user_id = r.user_id
           LEFT JOIN users org ON org.user_id = r.checked_in_by
           WHERE r.status = 'confirmed' AND r.checked_in_at IS NOT NULL
           ORDER BY r.checked_in_at DESC, r.registration_id DESC
           LIMIT ?""",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
