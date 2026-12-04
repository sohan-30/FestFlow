# OWNER: B
"""Registration business rules. Every check returns (ok: bool, message: str) unless stated.

All functions are STUBS: they return a safe "not allowed" placeholder until owner B implements them.
"""

NOT_IMPLEMENTED = "TODO – owner B: rule not implemented yet."


def check_team_size(event, member_ids):
    """Is the team size allowed for this event?"""
    # Rule: event['team_size_min'] <= len(member_ids) <= event['team_size_max']
    return False, NOT_IMPLEMENTED


def check_members_valid(conn, member_ids):
    """Are all member IDs real participants, with no duplicates?"""
    # Rule: every id exists in users with role 'participant'; no id appears twice.
    return False, NOT_IMPLEMENTED


def check_not_already_registered(conn, event_id, member_ids):
    """Is any member already in a confirmed registration for this event?"""
    # Rule: no member_id may appear in registration_members for a registration of this
    #       event whose status = 'confirmed'.
    return False, NOT_IMPLEMENTED


def check_capacity(conn, event_id, n):
    """Are there at least n seats left?"""
    # Rule: seats_left from the event_seats view >= n  (never count seats any other way).
    return False, NOT_IMPLEMENTED


def find_clashes(conn, user_id, event):
    """Return a list of the user's confirmed events that overlap `event` in time.

    Returns: list of event rows/dicts (empty list = no clash).
    """
    # Rule: same date AND existing.start_time < new.end_time AND new.start_time < existing.end_time,
    #       considering only the user's 'confirmed' registrations (as leader or member).
    return []


def register_team(conn, event_id, leader_id, member_ids, team_name):
    """Validate and create a registration.

    Returns: (True, registration_id) on success, or (False, error message).
    """
    # Rule: load the event, then run the checks in this order and stop at the first failure:
    #   check_team_size -> check_members_valid -> check_not_already_registered -> check_capacity
    # Then, inside BEGIN IMMEDIATE ... COMMIT (re-check capacity inside the transaction):
    #   new registration_id continues the pattern R010, R011, ...;
    #   INSERT INTO registrations (leader = user_id, status 'confirmed', registered_on = now);
    #   INSERT one registration_members row per member (leader included).
    #   ROLLBACK on any error.
    return False, NOT_IMPLEMENTED
