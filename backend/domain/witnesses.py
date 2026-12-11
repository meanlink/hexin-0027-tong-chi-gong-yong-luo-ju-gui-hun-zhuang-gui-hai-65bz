from core.errors import DomainError
from domain import seating
from domain.contracts import WitnessIn


def inspect(conn, loan, piece, body: WitnessIn, operator_id):
    seating.require_sorted(loan)
    if piece["status"] not in {"needs_witness", "proposed"}:
        raise DomainError(409, "Only a held piece can enter independent inspection")
    slot = conn.execute(
        "SELECT g.slot_code FROM gauge_slots g JOIN loan_slots l USING(case_code,slot_code) "
        "WHERE l.loan_id=%s AND g.engraved_stamp=%s", (loan["id"], body.observed_stamp),
    ).fetchone()
    if slot is None:
        raise DomainError(409, "Observed stamp does not match a checked-out slot in this case")
    seating.require_empty_slot(conn, loan["id"], slot["slot_code"])
    witness = conn.execute(
        "INSERT INTO return_witnesses(piece_id,loan_id,proposed_slot,observed_stamp,inspection_note,noted_by) "
        "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (piece_id) DO UPDATE SET proposed_slot=EXCLUDED.proposed_slot, "
        "observed_stamp=EXCLUDED.observed_stamp,inspection_note=EXCLUDED.inspection_note,noted_by=EXCLUDED.noted_by "
        "RETURNING *",
        (piece["id"], loan["id"], slot["slot_code"], body.observed_stamp, body.inspection_note, operator_id),
    ).fetchone()
    conn.execute("UPDATE return_pieces SET status='proposed' WHERE id=%s", (piece["id"],))
    return witness


def confirm(conn, loan, piece, observed_stamp, witness_id):
    seating.require_sorted(loan)
    if piece["status"] != "proposed":
        raise DomainError(409, "Operator examination is required first")
    witness = conn.execute("SELECT * FROM return_witnesses WHERE piece_id=%s", (piece["id"],)).fetchone()
    if witness["noted_by"] == witness_id:
        raise DomainError(409, "The confirmation must come from a second person")
    if witness["observed_stamp"] != observed_stamp:
        raise DomainError(409, "Independent stamp reading disagrees with the proposal")
    seated = seating.seat(conn, piece, witness["proposed_slot"])
    confirmation = conn.execute(
        "UPDATE return_witnesses SET confirmed_by=%s,confirmed_at=now() WHERE piece_id=%s RETURNING *",
        (witness_id, piece["id"]),
    ).fetchone()
    return {**seated, "witness": confirmation}
