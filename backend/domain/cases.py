from core.errors import DomainError
from domain.contracts import CaseIn, SlotIn


def lookup(conn, code, *, lock=False):
    statement = "SELECT * FROM gauge_cases WHERE code=%s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Gauge case not found")
    return row


def inventory(conn, code):
    return conn.execute(
        "SELECT s.slot_code,s.engraved_stamp,s.pitch_um,count(r.id) AS reference_count "
        "FROM gauge_slots s LEFT JOIN reference_readings r USING (case_code,slot_code) "
        "WHERE s.case_code=%s GROUP BY s.slot_code,s.engraved_stamp,s.pitch_um ORDER BY s.pitch_um",
        (code,),
    ).fetchall()


def view(conn, code):
    item = lookup(conn, code, lock=True)
    item["slots"] = inventory(conn, code)
    item["active_loan"] = conn.execute(
        "SELECT id,worksheet,borrower,state FROM gauge_loans WHERE case_code=%s AND stocked_at IS NULL",
        (code,),
    ).fetchone()
    return item


def create(conn, body: CaseIn):
    return conn.execute(
        "INSERT INTO gauge_cases(code,label,inspection_note) VALUES (%(code)s,%(label)s,%(inspection_note)s) RETURNING *",
        body.model_dump(),
    ).fetchone()


def add_slot(conn, code, body: SlotIn):
    lookup(conn, code, lock=True)
    live = conn.execute(
        "SELECT id FROM gauge_loans WHERE case_code=%s AND stocked_at IS NULL", (code,),
    ).fetchone()
    if live:
        raise DomainError(409, "Slot registry is fixed while its case is checked out")
    if len(inventory(conn, code)) >= 8:
        raise DomainError(409, "A gauge case can have at most eight registered slots")
    return conn.execute(
        "INSERT INTO gauge_slots(case_code,slot_code,engraved_stamp,pitch_um) VALUES (%s,%s,%s,%s) RETURNING *",
        (code, body.slot_code, body.engraved_stamp, body.pitch_um),
    ).fetchone()
