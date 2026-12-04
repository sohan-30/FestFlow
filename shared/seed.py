"""Load data/*.csv into the database on first run (only when events is empty)."""
import re
import sys
from pathlib import Path

from shared.db import transaction
from shared.loader import read_table
from shared.queries import table_counts

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

REQUIRED = {
    "users.csv": {"user_id", "role", "name"},
    "events.csv": {"event_id", "event_name", "category", "date", "start_time", "end_time", "capacity"},
    "registrations.csv": {"registration_id", "event_id", "user_id"},
}
ROLES = {"participant", "organiser"}
_TIME = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _warn(message):
    print(f"[seed] WARNING: {message}", file=sys.stderr)


def _load(filename):
    """Rows of data/<filename>; [] with a warning if the file is missing.
    Raises ValueError if a required header is missing."""
    path = DATA_DIR / filename
    if not path.exists():
        _warn(f"{filename} not found in {DATA_DIR} – skipped")
        return []
    rows = read_table(path)
    if rows:
        missing = REQUIRED[filename] - set(rows[0].keys())
        if missing:
            raise ValueError(f"{filename} is missing required column(s): {', '.join(sorted(missing))}")
    return rows


def _pad_time(value):
    """'9:00' -> '09:00'. None if it is not a valid HH:MM time."""
    match = _TIME.match(str(value or ""))
    if not match:
        return None
    hours, minutes = int(match.group(1)), int(match.group(2))
    if hours > 23 or minutes > 59:
        return None
    return f"{hours:02d}:{minutes:02d}"


def _to_int(value, default):
    if value is None:
        return default
    return int(str(value).strip())  # ValueError -> caller skips the row


def _members(leader_id, raw):
    """';'-separated ids -> list with the leader exactly once (first), no blanks, no duplicates."""
    members = [leader_id]
    for member_id in str(raw or "").split(";"):
        member_id = member_id.strip()
        if member_id and member_id not in members:
            members.append(member_id)
    return members


def seed_if_empty(conn):
    """Seed users, events, registrations and registration_members. Returns True if it seeded."""
    if conn.execute("SELECT 1 FROM events LIMIT 1").fetchone():
        return False  # already seeded: restarts and the debug reloader must not duplicate data

    users = _load("users.csv")
    events = _load("events.csv")
    registrations = _load("registrations.csv")

    with transaction(conn):
        # ---- users ----
        for n, u in enumerate(users, start=2):  # row 1 is the header
            role = (u.get("role") or "").lower()
            if not u.get("user_id") or not u.get("name"):
                _warn(f"users.csv row {n}: empty user_id or name – skipped")
                continue
            if role not in ROLES:
                _warn(f"users.csv row {n}: unknown role {u.get('role')!r} – skipped")
                continue
            conn.execute(
                "INSERT OR IGNORE INTO users (user_id, name, email, role) VALUES (?, ?, ?, ?)",
                (u["user_id"], u["name"], u.get("email"), role),
            )

        # ---- events ----
        for n, e in enumerate(events, start=2):
            start, end = _pad_time(e.get("start_time")), _pad_time(e.get("end_time"))
            try:
                capacity = _to_int(e.get("capacity"), None)
                size_min = _to_int(e.get("team_size_min"), 1)
                size_max = _to_int(e.get("team_size_max"), 1)
                fee = _to_int(e.get("fee_inr"), 0)
            except ValueError:
                _warn(f"events.csv row {n}: capacity/team size/fee is not a whole number – skipped")
                continue
            reason = None
            if not all(e.get(k) for k in ("event_id", "event_name", "category")):
                reason = "empty event_id, event_name or category"
            elif not _DATE.match(str(e.get("date") or "")):
                reason = f"date {e.get('date')!r} is not YYYY-MM-DD"
            elif start is None or end is None:
                reason = "start_time/end_time is not HH:MM"
            elif end <= start:
                reason = f"end_time {end} is not after start_time {start}"
            elif capacity is None or capacity <= 0:
                reason = "capacity must be > 0"
            elif size_min < 1 or size_min > size_max:
                reason = f"team size min {size_min} / max {size_max} is invalid"
            if reason:
                _warn(f"events.csv row {n}: {reason} – skipped")
                continue
            conn.execute(
                """INSERT OR IGNORE INTO events
                   (event_id, event_name, category, date, start_time, end_time, venue,
                    capacity, team_size_min, team_size_max, fee_inr)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (e["event_id"], e["event_name"], e["category"], e["date"], start, end,
                 e.get("venue"), capacity, size_min, size_max, fee),
            )

        # ---- registrations + members ----
        known_users = {r[0] for r in conn.execute("SELECT user_id FROM users")}
        known_events = {r[0] for r in conn.execute("SELECT event_id FROM events")}
        for n, r in enumerate(registrations, start=2):
            reg_id, event_id, leader = r.get("registration_id"), r.get("event_id"), r.get("user_id")
            if not reg_id:
                _warn(f"registrations.csv row {n}: empty registration_id – skipped")
                continue
            if event_id not in known_events:
                _warn(f"registrations.csv row {n}: unknown event {event_id!r} – skipped")
                continue
            if leader not in known_users:
                _warn(f"registrations.csv row {n}: unknown leader {leader!r} – skipped")
                continue
            conn.execute(
                """INSERT OR IGNORE INTO registrations
                   (registration_id, event_id, user_id, team_name, registered_on, status)
                   VALUES (?, ?, ?, ?, ?, 'confirmed')""",
                (reg_id, event_id, leader, r.get("team_name"), r.get("registered_on")),
            )
            for member_id in _members(leader, r.get("team_member_ids")):
                if member_id not in known_users:
                    _warn(f"registrations.csv row {n}: unknown member {member_id!r} – skipped")
                    continue
                conn.execute(
                    "INSERT OR IGNORE INTO registration_members (registration_id, user_id) VALUES (?, ?)",
                    (reg_id, member_id),
                )

    c = table_counts(conn)
    print(f"Seeded: {c['users']} users, {c['events']} events, "
          f"{c['registrations']} registrations, {c['members']} members")
    return True
