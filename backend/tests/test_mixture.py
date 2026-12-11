import unittest

from domain import mixture

NOMINAL_LEFT = 1000
NOMINAL_RIGHT = 1050
OFFSETS = (-16, -12, -8, -4, 4, 8, 12, 16)


def two_slots(extra_left_sets=0):
    left = [NOMINAL_LEFT + o for o in OFFSETS]
    right = [NOMINAL_RIGHT + o for o in OFFSETS]
    if extra_left_sets:
        left = left * (1 + extra_left_sets)
    return [
        {"slot_code": "L", "pitch_um": NOMINAL_LEFT, "engraved_stamp": "TS-L", "readings": left},
        {"slot_code": "R", "pitch_um": NOMINAL_RIGHT, "engraved_stamp": "TS-R", "readings": right},
    ]


def piece(point, stamp="TS-X"):
    return {"readings": [point, point, point], "intake_stamp": stamp}


class EqualPriorKdeTests(unittest.TestCase):
    def _posteriors(self, slots, point):
        model, origin, order, _digest, rows = mixture.fit(slots)
        _center, _span, _slot, _conf, _reasons, likelihoods = mixture.classify(
            model, origin, order, slots, piece(point),
        )
        self.assertEqual(rows, len(slots[0]["readings"]) + len(slots[1]["readings"]))
        return dict(likelihoods)

    def test_midpoint_is_half_when_left_has_extra_coupon_sets(self):
        # 左槽多录两套相同读数（8 -> 24 张），中点件对两槽把握必须仍在 49%-51%。
        posterior = self._posteriors(two_slots(extra_left_sets=2), 1025)
        self.assertAlmostEqual(posterior["L"], 0.5, places=9)
        self.assertAlmostEqual(posterior["R"], 0.5, places=9)
        for value in posterior.values():
            self.assertGreaterEqual(value, 0.49)
            self.assertLessEqual(value, 0.51)

    def test_balanced_eight_coupons_also_half_at_midpoint(self):
        posterior = self._posteriors(two_slots(), 1025)
        self.assertAlmostEqual(posterior["L"], 0.5, places=9)
        self.assertAlmostEqual(posterior["R"], 0.5, places=9)

    def test_piece_at_right_nominal_keeps_over_ninety_for_right(self):
        posterior = self._posteriors(two_slots(extra_left_sets=2), NOMINAL_RIGHT)
        self.assertGreaterEqual(posterior["R"], 0.90)
        self.assertLess(posterior["L"], 0.05)

    def test_extra_duplicates_do_not_reorder_posteriors(self):
        # 带宽由合并样本估计，非对称点的数值会有小幅变化；关键是归属方向不被
        # 券数翻转，且中点处保持精确 50/50（另见 test_midpoint_*）。
        point = 1022
        clean = self._posteriors(two_slots(), point)
        bloated = self._posteriors(two_slots(extra_left_sets=2), point)
        self.assertEqual(max(clean, key=clean.get), max(bloated, key=bloated.get))
        for slot in ("L", "R"):
            self.assertLess(abs(clean[slot] - bloated[slot]), 0.05)

    def test_calibration_gap_guardrails(self):
        thin = two_slots()
        thin[1]["readings"] = thin[1]["readings"][:7]
        with self.assertRaises(mixture.CalibrationGap):
            mixture.fit(thin)
        close = [
            {"slot_code": "A", "pitch_um": 1000, "engraved_stamp": "TS-A",
             "readings": [1000 + o for o in OFFSETS]},
            {"slot_code": "B", "pitch_um": 1005, "engraved_stamp": "TS-B",
             "readings": [1005 + o for o in OFFSETS]},
        ]
        with self.assertRaises(mixture.CalibrationGap):
            mixture.fit(close)

    def test_hold_reasons_for_the_two_named_pieces(self):
        slots = two_slots(extra_left_sets=2)
        model, origin, order, *_ = mixture.fit(slots)
        _c, _s, slot, confidence, reasons, _lk = mixture.classify(
            model, origin, order, slots, piece(1025),
        )
        self.assertIn("posterior_overlap", reasons)
        self.assertLess(confidence, 0.9)
        # 右槽公称值、刻印却是左槽：置信够高，但刻印不合必须挂起复量。
        _c, _s, slot, confidence, reasons, _lk = mixture.classify(
            model, origin, order, slots, piece(NOMINAL_RIGHT, stamp="TS-L"),
        )
        self.assertEqual(slot, "R")
        self.assertGreaterEqual(confidence, 0.9)
        self.assertIn("stamp_missing_or_disagrees", reasons)


if __name__ == "__main__":
    unittest.main()
