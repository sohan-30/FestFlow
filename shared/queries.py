"""Read-only queries shared by every module."""


def get_user(conn, user_id):
    """One user row, or None."""
    return conn.execute(
        "SELECT user_id, name, email, role FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()


def list_users(conn):
    """All users, organisers first, then by name."""
    return conn.execute(
        "SELECT user_id, name, email, role FROM users ORDER BY role, name"
    ).fetchall()


def events_with_seats(conn):
    """Every event with capacity, seats_taken and seats_left from the event_seats view."""
    return conn.execute(
        """SELECT e.*, s.seats_taken, s.seats_left
           FROM events e
           JOIN event_seats s ON s.event_id = e.event_id
           ORDER BY e.date, e.start_time"""
    ).fetchall()


def table_counts(conn):
    """Row counts used by the seed message, reset-db and the temporary home page."""
    return {
        "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        "registrations": conn.execute("SELECT COUNT(*) FROM registrations").fetchone()[0],
        "members": conn.execute("SELECT COUNT(*) FROM registration_members").fetchone()[0],
    }
