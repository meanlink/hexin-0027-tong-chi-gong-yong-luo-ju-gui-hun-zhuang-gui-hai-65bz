from core.errors import DomainError
from core.jobs import enqueue
from domain.contracts import PieceIn


def receive(conn, row, bag_seal):
    if row["state"] != "out":
        raise DomainError(409, "Only an outstanding case can start bag intake")
    return conn.execute(
        "UPDATE gauge_loans SET state='receiving',bag_seal=%s WHERE id=%s RETURNING *", (bag_seal, row["id"]),
    ).fetchone()


def add_piece(conn, row, body: PieceIn):
    if row["state"] != "receiving":
        raise DomainError(409, "Record measurements before sealing the bag")
    expected, observed = counts(conn, row["id"])
    if observed >= expected:
        raise DomainError(409, "Bag already has one candidate piece per checked-out slot")
    piece = conn.execute(
        "INSERT INTO return_pieces(loan_id,piece_tag,intake_stamp,urgent) VALUES (%s,%s,%s,%s) RETURNING *",
        (row["id"], body.piece_tag, body.intake_stamp, body.urgent),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO return_readings(piece_id,replicate,reading_um) VALUES (%s,%s,%s)",
            [(piece["id"], index, reading) for index, reading in enumerate(body.readings_um, 1)],
        )
    return {**piece, "readings_um": body.readings_um}


def remove_piece(conn, row, piece_id):
    if row["state"] != "receiving":
        raise DomainError(409, "Measurements are fixed once the return bag is sealed")
    piece = conn.execute(
        "SELECT id FROM return_pieces WHERE loan_id=%s AND id=%s", (row["id"], piece_id),
    ).fetchone()
    if piece is None:
        raise DomainError(404, "Piece is not in this return bag")
    conn.execute("DELETE FROM return_readings WHERE piece_id=%s", (piece_id,))
    conn.execute("DELETE FROM return_pieces WHERE id=%s", (piece_id,))
    return {"removed_piece": piece_id}


def counts(conn, loan_id):
    result = conn.execute(
        "SELECT (SELECT count(*) FROM loan_slots WHERE loan_id=%s) AS expected,"
        "(SELECT count(*) FROM return_pieces WHERE loan_id=%s) AS observed", (loan_id, loan_id),
    ).fetchone()
    return result["expected"], result["observed"]


def seal(conn, row):
    if row["state"] not in {"receiving", "needs_calibration"}:
        raise DomainError(409, "Only open intake or a calibration hold can be sent to the sorter")
    expected, observed = counts(conn, row["id"])
    if expected != observed:
        raise DomainError(409, f"Return bag has {observed} pieces for {expected} checked-out slots")
    job = enqueue(conn, "sort_gauge_return", {"loan_id": row["id"]})
    conn.execute(
        "UPDATE gauge_loans SET state='waiting_model',job_id=%s,calibration_detail=NULL WHERE id=%s",
        (job["id"], row["id"]),
    )
    return {"loan_id": row["id"], "state": "waiting_model", "job_id": job["id"]}
