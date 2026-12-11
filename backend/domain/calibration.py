from core.errors import DomainError
from domain.contracts import ReferenceIn


def add_reference(conn, case_code, slot_code, body: ReferenceIn):
    slot = conn.execute(
        "SELECT pitch_um FROM gauge_slots WHERE case_code=%s AND slot_code=%s", (case_code, slot_code),
    ).fetchone()
    if slot is None:
        raise DomainError(404, "Gauge slot not found")
    if abs(body.reading_um - slot["pitch_um"]) > 100:
        raise DomainError(409, "Reference reading differs from nominal pitch by more than 100 micrometres")
    return conn.execute(
        "INSERT INTO reference_readings(case_code,slot_code,coupon,reading_um) VALUES (%s,%s,%s,%s) RETURNING *",
        (case_code, slot_code, body.coupon, body.reading_um),
    ).fetchone()


def snapshot(conn, loan_id):
    return conn.execute(
        """SELECT g.slot_code,g.pitch_um,g.engraved_stamp,
               ARRAY(SELECT r.reading_um FROM reference_readings r
                     WHERE r.case_code=g.case_code AND r.slot_code=g.slot_code
                     ORDER BY r.id DESC LIMIT 24) AS readings
           FROM loan_slots l JOIN gauge_slots g USING (case_code,slot_code)
           WHERE l.loan_id=%s ORDER BY g.pitch_um""",
        (loan_id,),
    ).fetchall()
