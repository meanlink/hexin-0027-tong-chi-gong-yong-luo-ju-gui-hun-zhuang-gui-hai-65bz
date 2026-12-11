from core.errors import DomainError


def require_sorted(loan):
    if loan["state"] != "sorted":
        raise DomainError(409, "Return bag must be sorted before placing its pieces")


def piece_for_loan(conn, loan_id, piece_id):
    piece = conn.execute(
        "SELECT * FROM return_pieces WHERE loan_id=%s AND id=%s", (loan_id, piece_id),
    ).fetchone()
    if piece is None:
        raise DomainError(404, "Piece is not in this return bag")
    return piece


def require_empty_slot(conn, loan_id, slot):
    if conn.execute(
        "SELECT id FROM return_pieces WHERE loan_id=%s AND assigned_slot=%s", (loan_id, slot),
    ).fetchone():
        raise DomainError(409, "Slot already has a seated piece")


def seat(conn, item, slot):
    require_empty_slot(conn, item["loan_id"], slot)
    return conn.execute(
        "UPDATE return_pieces SET status='seated',assigned_slot=%s WHERE id=%s RETURNING *",
        (slot, item["id"]),
    ).fetchone()


def accept_suggestion(conn, loan, item):
    require_sorted(loan)
    if item["status"] != "can_seat":
        raise DomainError(409, "Held pieces require two matching stamp inspections")
    return seat(conn, item, item["suggested_slot"])
