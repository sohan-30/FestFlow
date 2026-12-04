# OWNER: A
"""Load data/*.csv into SQLite. Runs only when the events table is empty."""
import csv
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _read_csv(path):
    """Rows as dicts with stripped keys/values; [] (with a warning) if the file is missing."""
    if not path.exists():
        print(f"[seed] {path.name} not found in {path.parent} – skipped.")
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [
            {(k or "").strip(): (v or "").strip() for k, v in row.items()}
            for row in csv.DictReader(f)
        ]


def _members_for(leader_id, raw_ids):
    """';'-separated ids -> unique list that always includes the leader (leader first)."""
    ids = [m.strip() for m in raw_ids.split(";") if m.strip()]
    members = [leader_id]
    for m in ids:
        if m not in members:
            members.append(m)
    return members


def seed_from_csv(conn, data_dir=DATA_DIR):
    """Seed users, events, registrations and registration_members. Returns True if it seeded."""
    data_dir = Path(data_dir)
    if conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] > 0:
        return False

    users = _read_csv(data_dir / "users.csv")
    events = _read_csv(data_dir / "events.csv")
    registrations = _read_csv(data_dir / "registrations.csv")

    try:
        conn.executemany(
            "INSERT OR IGNORE INTO users (user_id, name, email, role) VALUES (?, ?, ?, ?)",
            [(u["user_id"], u["name"], u.get("email") or None, u["role"].lower()) for u in users],
        )
        conn.executemany(
            """INSERT INTO events (event_id, event_name, category, date, start_time, end_time,
                                   venue, capacity, team_size_min, team_size_max, fee_inr)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    e["event_id"], e["event_name"], e["category"], e["date"],
                    e["start_time"], e["end_time"], e.get("venue") or None,
                    int(e["capacity"]),
                    int(e.get("team_size_min") or 1),
                    int(e.get("team_size_max") or 1),
                    int(e.get("fee_inr") or 0),
                )
                for e in events
            ],
        )
        member_rows = 0
        for r in registrations:
            conn.execute(
                """INSERT INTO registrations (registration_id, event_id, user_id, team_name, registered_on)
                   VALUES (?, ?, ?, ?, ?)""",
                (r["registration_id"], r["event_id"], r["user_id"],
                 r.get("team_name") or None, r.get("registered_on") or None),
            )
            for member_id in _members_for(r["user_id"], r.get("team_member_ids", "")):
                conn.execute(
                    "INSERT INTO registration_members (registration_id, user_id) VALUES (?, ?)",
                    (r["registration_id"], member_id),
                )
                member_rows += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    print(f"[seed] {len(users)} users, {len(events)} events, "
          f"{len(registrations)} registrations, {member_rows} members.")
    return True
