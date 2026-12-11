from domain import calibration, loans, mixture


def sort_return(conn, loan_id):
    loan = loans.loan(conn, loan_id, lock=True)
    if loan["state"] != "waiting_model":
        return {"loan_id": loan_id, "state": loan["state"], "processed": False}
    slots = calibration.snapshot(conn, loan_id)
    try:
        model, origin, order, digest, model_rows = mixture.fit(slots)
    except mixture.CalibrationGap as gap:
        conn.execute(
            "UPDATE gauge_loans SET state='needs_calibration',calibration_detail=%s WHERE id=%s",
            (str(gap), loan_id),
        )
        return {"loan_id": loan_id, "state": "needs_calibration", "reason": str(gap)}

    pieces = conn.execute(
        "SELECT p.id,p.intake_stamp,array_agg(r.reading_um ORDER BY r.replicate) AS readings "
        "FROM return_pieces p JOIN return_readings r ON r.piece_id=p.id "
        "WHERE p.loan_id=%s GROUP BY p.id ORDER BY p.id", (loan_id,),
    ).fetchall()
    witness_count = 0
    for piece in pieces:
        center, span, slot, confidence, reasons, likelihoods = mixture.classify(model, origin, order, slots, piece)
        status = "needs_witness" if reasons else "can_seat"
        witness_count += bool(reasons)
        conn.execute(
            "UPDATE return_pieces SET status=%s,hold_reasons=%s,suggested_slot=%s,confidence=%s,center_um=%s,span_um=%s "
            "WHERE id=%s",
            (status, reasons, slot, confidence, center, span, piece["id"]),
        )
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO piece_likelihoods(piece_id,loan_id,slot_code,probability) VALUES (%s,%s,%s,%s)",
                [(piece["id"], loan_id, slot_code, probability) for slot_code, probability in likelihoods],
            )
    conn.execute(
        "UPDATE gauge_loans SET state='sorted',model_digest=%s,model_rows=%s WHERE id=%s",
        (digest, model_rows, loan_id),
    )
    return {
        "loan_id": loan_id, "state": "sorted", "sorted_pieces": len(pieces),
        "requires_witness": witness_count, "model_rows": model_rows, "model_digest": digest,
    }
