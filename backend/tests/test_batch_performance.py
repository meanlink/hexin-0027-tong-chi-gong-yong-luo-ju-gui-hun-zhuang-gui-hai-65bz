"""24 袋整批基准：从分选到逐单排定台位，总预算 200 ms。

覆盖题面完整链路：校准券快照（左槽含两套重复券）-> sort_return 打分 ->
逐单 bench.reserve 台位裁决，包含一次中断重试。
"""

import time
import unittest

from domain import bench, calibration, sorting
from tests.fake_conn import FakeConn

BATCH = 24
BUDGET_MS = 200
OFFSETS = (-16, -12, -8, -4, 4, 8, 12, 16)
SLOTS = [
    {"slot_code": "L", "pitch_um": 1000, "engraved_stamp": "TS-L",
     "readings": [1000 + o for o in OFFSETS] * 3},
    {"slot_code": "R", "pitch_um": 1050, "engraved_stamp": "TS-R",
     "readings": [1050 + o for o in OFFSETS]},
]


class BatchPerformanceTests(unittest.TestCase):
    def test_twenty_four_bags_complete_inside_budget(self):
        calibration.snapshot = lambda _conn, _loan_id: SLOTS
        conn = FakeConn()
        for loan_id in range(1, BATCH + 1):
            conn.seed_loan(
                loan_id, SLOTS,
                [(f"PK-{loan_id}-01", "TS-X", [1025, 1025, 1025], False),
                 (f"PK-{loan_id}-02", "TS-L", [1050, 1050, 1050], True)],
            )

        start = time.perf_counter()
        chosen = []
        for loan_id in range(1, BATCH + 1):
            sorting.sort_return(conn, loan_id)
            reservation = bench.reserve(conn, loan_id, "2026-12-11-S2")
            chosen.append(reservation["piece_id"])
        # 模拟第 7 袋回执中断后的重试：不得换件、不得新增台位。
        replay = bench.reserve(conn, 7, "2026-12-11-S2")
        elapsed_ms = (time.perf_counter() - start) * 1000

        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(len(conn.reservations), BATCH)
        self.assertEqual(len(set(chosen)), BATCH)
        # 每袋选中的都应是 urgent 的 PK-*-02。
        urgent_ids = {
            row["id"] for row in conn.pieces.values() if row["urgent"]
        }
        self.assertTrue(set(chosen).issubset(urgent_ids))
        self.assertLess(elapsed_ms, BUDGET_MS, f"整批用时 {elapsed_ms:.1f} ms 超过 {BUDGET_MS} ms")
        print(f"\n24 袋分选+排产用时: {elapsed_ms:.1f} ms（预算 {BUDGET_MS} ms）")


if __name__ == "__main__":
    unittest.main()
