"""内存假连接：只实现 sorting.py / bench.py 用到的 SQL 与游标接口。"""

from contextlib import contextmanager


class Result:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def executemany(self, statement, parameters):
        for params in parameters:
            self.conn.execute(statement, params)


class FakeConn:
    def __init__(self):
        self.loans = {}
        self.pieces = {}          # id -> row
        self.readings = {}        # piece_id -> {replicate: reading}
        self.likelihoods = []     # (piece_id, loan_id, slot_code, probability)
        self.reservations = {}    # (loan_id, shift_key) -> row
        self.next_piece = 1
        self.next_reservation = 1
        self.advisory_locks = set()
        self.commits = 0

    @contextmanager
    def transaction(self):
        yield self
        self.commits += 1

    def cursor(self):
        return FakeCursor(self)

    # -- 测试辅助 -------------------------------------------------------------
    def seed_loan(self, loan_id, slots, pieces, state="waiting_model"):
        self.loans[loan_id] = {"id": loan_id, "state": state}
        self.slots = slots
        for tag, stamp, readings, urgent in pieces:
            piece_id = self.next_piece
            self.next_piece += 1
            self.pieces[piece_id] = {
                "id": piece_id, "loan_id": loan_id, "piece_tag": tag,
                "intake_stamp": stamp, "urgent": urgent,
                "status": "unscored", "hold_reasons": [], "suggested_slot": None,
                "confidence": None, "center_um": None, "span_um": None,
            }
            for replicate, reading in enumerate(readings, 1):
                self.readings.setdefault(piece_id, {})[replicate] = reading

    def loan_pieces(self, loan_id):
        return [row for row in self.pieces.values() if row["loan_id"] == loan_id]

    # -- SQL 入口 -------------------------------------------------------------
    def execute(self, statement, params=None):
        params = params or ()
        sql = " ".join(statement.split())

        if sql.startswith("SELECT * FROM gauge_loans WHERE id=%s FOR UPDATE"):
            return Result([dict(self.loans[params[0]])])
        if sql.startswith("SELECT * FROM gauge_loans WHERE id=%s"):
            loan = self.loans.get(params[0])
            return Result([dict(loan)] if loan else [])
        if sql.startswith("SELECT pg_advisory_xact_lock"):
            self.advisory_locks.add(params[0])
            return Result([])
        if sql.startswith("SELECT p.id,p.intake_stamp,array_agg"):
            loan_id = params[0]
            rows = []
            for piece in sorted(self.loan_pieces(loan_id), key=lambda r: r["id"]):
                readings = [self.readings[piece["id"]][k]
                            for k in sorted(self.readings[piece["id"]])]
                rows.append({"id": piece["id"], "intake_stamp": piece["intake_stamp"],
                             "readings": readings})
            return Result(rows)
        if sql.startswith("SELECT p.id,p.piece_tag,p.urgent,p.status,p.confidence,p.hold_reasons,p.suggested_slot"):
            reserved = {row["piece_id"] for row in self.reservations.values()}
            return Result([
                dict(row) for row in self.loan_pieces(params[0]) if row["id"] not in reserved
            ])
        if sql.startswith("SELECT b.*,p.piece_tag,p.urgent FROM bench_reservations b"):
            loan_id, shift_key = params
            row = self.reservations.get((loan_id, shift_key))
            return Result([dict(row)] if row else [])

        if sql.startswith("UPDATE gauge_loans SET state='needs_calibration'"):
            self.loans[params[1]]["state"] = "needs_calibration"
            self.loans[params[1]]["calibration_detail"] = params[0]
            return Result([])
        if sql.startswith("UPDATE gauge_loans SET state='sorted'"):
            digest, model_rows, loan_id = params
            self.loans[loan_id].update(state="sorted", model_digest=digest, model_rows=model_rows)
            return Result([])
        if sql.startswith("UPDATE return_pieces SET status=%s,hold_reasons=%s,suggested_slot=%s"):
            status, reasons, slot, confidence, center, span, piece_id = params
            self.pieces[piece_id].update(
                status=status, hold_reasons=list(reasons), suggested_slot=slot,
                confidence=confidence, center_um=center, span_um=span,
            )
            return Result([])
        if sql.startswith("INSERT INTO piece_likelihoods"):
            self.likelihoods.append(params)
            return Result([])
        if sql.startswith("INSERT INTO bench_reservations"):
            loan_id, shift_key, piece_id = params
            reservation_id = self.next_reservation
            self.next_reservation += 1
            row = {
                "id": reservation_id, "loan_id": loan_id, "shift_key": shift_key,
                "piece_id": piece_id, "bench_code": "REMEASURE-1",
            }
            self.reservations[(loan_id, shift_key)] = row
            return Result([dict(row)])
        raise AssertionError(f"unexpected SQL: {sql}")
