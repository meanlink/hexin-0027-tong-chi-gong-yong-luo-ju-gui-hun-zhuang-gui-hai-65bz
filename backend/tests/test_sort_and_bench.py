import unittest

from domain import bench, calibration, sorting
from tests.fake_conn import FakeConn

NOMINAL_LEFT = 1000
NOMINAL_RIGHT = 1050
OFFSETS = (-16, -12, -8, -4, 4, 8, 12, 16)
SLOTS = [
    {"slot_code": "L", "pitch_um": NOMINAL_LEFT, "engraved_stamp": "TS-L",
     "readings": [NOMINAL_LEFT + o for o in OFFSETS] * 3},
    {"slot_code": "R", "pitch_um": NOMINAL_RIGHT, "engraved_stamp": "TS-R",
     "readings": [NOMINAL_RIGHT + o for o in OFFSETS]},
]


class EndToEndBagTests(unittest.TestCase):
    def setUp(self):
        self.conn = FakeConn()
        # 两片：PK-01 磨光中点件（普通），PK-02 量在右槽公称、刻印像左槽（急件）。
        self.conn.seed_loan(
            1, SLOTS,
            [("PK-01", "TS-X", [1025, 1025, 1025], False),
             ("PK-02", "TS-L", [1050, 1050, 1050], True)],
        )
        self._patch_snapshot()

    def _patch_snapshot(self):
        original = calibration.snapshot

        def fake_snapshot(_conn, _loan_id):
            return SLOTS

        calibration.snapshot = fake_snapshot
        self.addCleanup(lambda: setattr(calibration, "snapshot", original))

    def test_sort_then_bench_picks_the_urgent_right_nominal_piece(self):
        result = sorting.sort_return(self.conn, 1)
        self.assertEqual(result["state"], "sorted")
        pieces = {row["piece_tag"]: row for row in self.conn.loan_pieces(1)}
        polished = pieces["PK-01"]
        urgent = pieces["PK-02"]
        self.assertEqual(polished["status"], "needs_witness")
        self.assertEqual(urgent["status"], "needs_witness")
        self.assertLess(polished["confidence"], 0.51)
        self.assertGreater(polished["confidence"], 0.49)
        self.assertGreaterEqual(urgent["confidence"], 0.9)

        reservation = bench.reserve(self.conn, 1, "2026-12-11-S2")
        self.assertFalse(reservation["idempotent_replay"])
        self.assertEqual(reservation["piece_id"], urgent["id"])
        self.assertEqual([d["piece_id"] for d in reservation["deferred"]], [polished["id"]])

    def test_retry_keeps_the_same_piece_and_never_claims_a_second_slot(self):
        sorting.sort_return(self.conn, 1)
        first = bench.reserve(self.conn, 1, "2026-12-11-S2")
        second = bench.reserve(self.conn, 1, "2026-12-11-S2")
        self.assertTrue(second["idempotent_replay"])
        self.assertEqual(second["piece_id"], first["piece_id"])
        self.assertEqual(len(self.conn.reservations), 1)

    def test_concurrent_submissions_for_one_bag_share_one_slot(self):
        sorting.sort_return(self.conn, 1)
        # 两个值班员同袋同班并发提交：串行化后只有一个台位，裁决结果一致。
        a = bench.reserve(self.conn, 1, "2026-12-11-S2")
        b = bench.reserve(self.conn, 1, "2026-12-11-S2")
        self.assertEqual(a["piece_id"], b["piece_id"])
        self.assertEqual(len(self.conn.reservations), 1)
        self.assertIn(910_001, self.conn.advisory_locks)

    def test_next_shift_still_has_one_free_slot_for_the_deferred_piece(self):
        sorting.sort_return(self.conn, 1)
        this_shift = bench.reserve(self.conn, 1, "2026-12-11-S2")
        next_shift = bench.reserve(self.conn, 1, "2026-12-11-S3")
        self.assertNotEqual(this_shift["piece_id"], next_shift["piece_id"])
        self.assertEqual(len(self.conn.reservations), 2)

    def test_calibration_gap_moves_loan_to_hold(self):
        thin = [dict(SLOTS[0]), dict(SLOTS[1], readings=SLOTS[1]["readings"][:7])]
        calibration.snapshot = lambda _conn, _loan_id: thin
        result = sorting.sort_return(self.conn, 1)
        self.assertEqual(result["state"], "needs_calibration")


if __name__ == "__main__":
    unittest.main()
