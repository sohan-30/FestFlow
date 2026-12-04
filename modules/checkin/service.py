# OWNER: C
"""Check-in business logic. STUBS: return safe placeholders until owner C implements them."""


def check_in(conn, registration_id, organiser_id):
    """Mark a ticket as checked in.

    Returns: (True, success message) or (False, reason: unknown ticket / cancelled / already checked in).
    """
    # Rule: UPDATE registrations SET checked_in_at = <now>, checked_in_by = organiser_id
    #       WHERE registration_id = ? AND status = 'confirmed' AND checked_in_at IS NULL;
    #       rowcount decides: 1 -> success; 0 -> look the ticket up to explain why it failed.
    return False, "TODO – owner C: check-in not implemented yet."


def attendance_count(conn):
    """Number of registrations checked in so far.

    Returns: int
    """
    # Rule: COUNT(*) FROM registrations WHERE checked_in_at IS NOT NULL AND status = 'confirmed'.
    return 0
