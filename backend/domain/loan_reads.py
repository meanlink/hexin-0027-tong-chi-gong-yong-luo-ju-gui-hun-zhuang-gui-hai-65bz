from core.errors import DomainError


def detail(conn, loan_id):
    row = conn.execute(
        """SELECT l.*,
               ARRAY(SELECT s.slot_code FROM loan_slots s WHERE s.loan_id=l.id ORDER BY s.slot_code) AS expected_slots,
               COALESCE((
                   SELECT jsonb_agg(to_jsonb(p) || jsonb_build_object(
                       'readings_um', ARRAY(SELECT r.reading_um FROM return_readings r WHERE r.piece_id=p.id ORDER BY replicate),
                       'likelihoods', COALESCE((SELECT jsonb_object_agg(d.slot_code,d.probability)
                                               FROM piece_likelihoods d WHERE d.piece_id=p.id), '{}'::jsonb),
                       'witness', (SELECT to_jsonb(w) FROM return_witnesses w WHERE w.piece_id=p.id)
                   ) ORDER BY p.id)
                   FROM return_pieces p WHERE p.loan_id=l.id
               ),'[]'::jsonb) AS pieces
           FROM gauge_loans l WHERE l.id=%s""", (loan_id,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Gauge case loan not found")
    return row


def browse(conn, state):
    if state is None:
        return conn.execute("SELECT * FROM gauge_loans ORDER BY id DESC LIMIT 100").fetchall()
    return conn.execute(
        "SELECT * FROM gauge_loans WHERE state=%s ORDER BY id DESC LIMIT 100", (state,),
    ).fetchall()
