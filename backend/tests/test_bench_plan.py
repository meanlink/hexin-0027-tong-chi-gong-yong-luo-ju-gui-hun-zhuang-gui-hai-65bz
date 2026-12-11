import unittest

from domain import bench


def p(piece_id, urgent=False, confidence=0.5, status="needs_witness", reasons=("posterior_overlap",)):
    return {
        "id": piece_id, "piece_tag": f"PK-{piece_id:02d}", "urgent": urgent,
        "status": status, "confidence": confidence, "hold_reasons": list(reasons),
        "suggested_slot": "R",
    }


class PlanningPolicyTests(unittest.TestCase):
    def test_urgent_piece_takes_the_single_bench_even_with_lower_confidence(self):
        # 磨光中点件 PK-01（普通，50/50）与急用的右公称件 PK-02（urgent，99%+ 但刻印不合）。
        polished = p(1, urgent=False, confidence=0.5)
        urgent = p(2, urgent=True, confidence=0.990455, reasons=("stamp_missing_or_disagrees",))
        chosen = bench.plan_shift([polished, urgent])
        self.assertEqual(chosen["id"], 2)

    def test_no_urgent_prefers_higher_confidence(self):
        a = p(1, urgent=False, confidence=0.5)
        b = p(2, urgent=False, confidence=0.93)
        self.assertEqual(bench.plan_shift([a, b])["id"], 2)

    def test_ties_break_by_lowest_piece_id_for_determinism(self):
        a = p(1, urgent=True, confidence=0.9)
        b = p(2, urgent=True, confidence=0.9)
        self.assertEqual(bench.plan_shift([a, b])["id"], 1)

    def test_seated_and_clear_pieces_are_not_candidates(self):
        seated = p(1, urgent=True, status="seated", reasons=[])
        clear = p(2, status="can_seat", reasons=[])
        self.assertIsNone(bench.plan_shift([seated, clear]))

    def test_shift_key_is_stable_within_an_eight_hour_shift(self):
        from datetime import datetime, timezone
        self.assertEqual(
            bench.current_shift(datetime(2026, 12, 11, 7, 59, tzinfo=timezone.utc)),
            "2026-12-11-S1",
        )
        self.assertEqual(
            bench.current_shift(datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)),
            "2026-12-11-S2",
        )
        self.assertEqual(
            bench.current_shift(datetime(2026, 12, 11, 23, 59, tzinfo=timezone.utc)),
            "2026-12-11-S3",
        )


if __name__ == "__main__":
    unittest.main()
