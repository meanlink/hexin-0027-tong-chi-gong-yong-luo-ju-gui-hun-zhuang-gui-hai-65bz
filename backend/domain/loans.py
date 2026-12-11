from core.errors import DomainError
from domain import cases
from domain.contracts import LoanIn


def issue(conn, body: LoanIn, issued_by):
    cases.lookup(conn, body.case_code, lock=True)
    if conn.execute(
        "SELECT id FROM gauge_loans WHERE case_code=%s AND stocked_at IS NULL", (body.case_code,),
    ).fetchone():
        raise DomainError(409, "Case has an outstanding loan")
    slots = cases.inventory(conn, body.case_code)
    if len(slots) < 2:
        raise DomainError(409, "Register at least two slots before issuing the case")
    loan = conn.execute(
        "INSERT INTO gauge_loans(case_code,worksheet,borrower,issued_by) VALUES (%s,%s,%s,%s) RETURNING *",
        (body.case_code, body.worksheet, body.borrower, issued_by),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO loan_slots(loan_id,case_code,slot_code) VALUES (%s,%s,%s)",
            [(loan["id"], body.case_code, s["slot_code"]) for s in slots],
        )
    return loan


def loan(conn, loan_id, *, lock=False):
    statement = "SELECT * FROM gauge_loans WHERE id=%s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (loan_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Gauge case loan not found")
    return row


def close(conn, row):
    if row["state"] != "sorted":
        raise DomainError(409, "Sort the return bag before restocking its case")
    missing = conn.execute(
        "SELECT s.slot_code FROM loan_slots s WHERE s.loan_id=%s AND NOT EXISTS "
        "(SELECT 1 FROM return_pieces p WHERE p.loan_id=s.loan_id AND p.assigned_slot=s.slot_code) "
        "ORDER BY s.slot_code", (row["id"],),
    ).fetchall()
    if missing:
        raise DomainError(409, "Unfilled slots: " + ", ".join(item["slot_code"] for item in missing))
    return conn.execute(
        "UPDATE gauge_loans SET state='stocked',stocked_at=now() WHERE id=%s RETURNING *", (row["id"],),
    ).fetchone()
