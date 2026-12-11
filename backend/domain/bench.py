"""复量台位裁决。

一个归还纸袋（一份领用单）每个班次只排得下一片上复量台。分选后所有被挂起
（hold_reasons 非空且未归位）的齿片都是候选，裁决规则必须确定、可重放：

1. 下一班等着领用的急件（intake 时标 urgent）优先；
2. 同为急件或同为普通件时，模型置信度高的先上台——争议越小越快能放归；
3. 仍并列时按件号升序，保证并发/重试拿到完全一致的结果。

已存在的台位预约原样返回，因此回执中断后重试不会改换齿片，另一片继续等下一班。
"""

from datetime import datetime, timezone

from core.errors import DomainError
from domain.seating import require_sorted

# 与 bench_reservations 的 (loan_id, shift_key) 唯一约束配合：
# 事务级咨询锁把同袋并发的两个提交串行化，后到者读到既有预约而不是撞约束。
_ADVISORY_BASE = 910_000


def current_shift(now: datetime | None = None) -> str:
    moment = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    # 三班制：00-08、08-16、16-24（UTC），同一班内反复调用结果稳定。
    return f"{moment.date().isoformat()}-S{moment.hour // 8 + 1}"


def plan_shift(pieces):
    """纯函数：从候选齿片中选出本班唯一上台件，无候选返回 None。"""
    candidates = [
        piece for piece in pieces
        if piece["hold_reasons"] and piece["status"] != "seated"
    ]
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda piece: (bool(piece["urgent"]), piece["confidence"] or 0.0, -piece["id"]),
    )


def _eligible_pieces(conn, loan_id):
    # 已在更早班次排过台位的件不再参与后续裁决，否则被推迟的件会一直轮空。
    return conn.execute(
        "SELECT p.id,p.piece_tag,p.urgent,p.status,p.confidence,p.hold_reasons,p.suggested_slot "
        "FROM return_pieces p WHERE p.loan_id=%s AND NOT EXISTS "
        "(SELECT 1 FROM bench_reservations b WHERE b.piece_id=p.id) ORDER BY p.id",
        (loan_id,),
    ).fetchall()


def _reservation_row(conn, loan_id, shift_key):
    return conn.execute(
        "SELECT b.*,p.piece_tag,p.urgent FROM bench_reservations b "
        "JOIN return_pieces p ON p.id=b.piece_id "
        "WHERE b.loan_id=%s AND b.shift_key=%s",
        (loan_id, shift_key),
    ).fetchone()


def reserve(conn, loan_id, shift_key=None):
    shift_key = shift_key or current_shift()
    loan = conn.execute(
        "SELECT * FROM gauge_loans WHERE id=%s FOR UPDATE", (loan_id,),
    ).fetchone()
    if loan is None:
        raise DomainError(404, "Gauge case loan not found")
    require_sorted(loan)
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (_ADVISORY_BASE + loan_id,))

    existing = _reservation_row(conn, loan_id, shift_key)
    if existing is not None:
        # 幂等：重试/并发重复提交都沿用第一次排定的齿片。
        existing["idempotent_replay"] = True
        return existing

    pieces = _eligible_pieces(conn, loan_id)
    chosen = plan_shift([dict(piece) for piece in pieces])
    if chosen is None:
        raise DomainError(409, "No held pieces in this bag are awaiting remeasurement")
    row = conn.execute(
        "INSERT INTO bench_reservations(loan_id,shift_key,piece_id) "
        "VALUES (%s,%s,%s) RETURNING *",
        (loan_id, shift_key, chosen["id"]),
    ).fetchone()
    deferred = [
        {"piece_id": piece["id"], "piece_tag": piece["piece_tag"],
         "urgent": piece["urgent"], "deferred_to_next_shift": True}
        for piece in pieces
        if piece["id"] != chosen["id"] and piece["hold_reasons"]
    ]
    return {
        **row,
        "piece_tag": chosen["piece_tag"],
        "urgent": chosen["urgent"],
        "idempotent_replay": False,
        "deferred": deferred,
        "policy": ["urgent_first", "then_highest_confidence", "then_lowest_piece_id"],
    }


def lookup(conn, loan_id, shift_key=None):
    shift_key = shift_key or current_shift()
    row = _reservation_row(conn, loan_id, shift_key)
    if row is None:
        raise DomainError(404, "No bench reservation for this bag and shift")
    return row
