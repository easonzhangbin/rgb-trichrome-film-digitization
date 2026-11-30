# SPDX-License-Identifier: GPL-3.0-only

from dataclasses import replace
import unittest

import numpy as np

from rgb_balance_core.__main__ import synthetic_triplet
from rgb_balance_core.cfa import measure_cfa
from rgb_balance_core.confirmation import StableConfirmation
from rgb_balance_core.guards import lower_clipped_lights, reference_recovery_channels
from rgb_balance_core.meter import measure_triplet, relative_error
from rgb_balance_core.solver import _validated_pwm_slope, next_compares


class MeterTests(unittest.TestCase):
    def test_relative_error_uses_middle_median(self):
        self.assertEqual(relative_error((0.32, 0.4, 0.44)), (0.4, (-20.0, 0.0, 10.0), 20.0))
        with self.assertRaises(ValueError):
            relative_error((0.0, 0.3, 0.4))

    def test_black_and_white_levels_and_both_green_sites(self):
        pattern = np.tile(np.array([[0, 1], [3, 2]], dtype=np.uint8), (12, 12))
        values = np.array([100, 300, 100, 700], dtype=np.uint16)[pattern]
        black = (100, 100, 100, 100)
        white = (1100, 1100, 1100, 1100)
        reading = measure_cfa(values, pattern, black, white, (1, 3))
        self.assertEqual(reading["sample_count"], 288)
        self.assertAlmostEqual(reading["median"], (0.2 + 0.6) / 2)
        self.assertFalse(reading["issues"])

    def test_full_guard_rejects_but_identical_roi_preserves_measurement(self):
        frames = synthetic_triplet((640, 640, 640))
        frame = frames["G"]
        mosaic = frame.mosaic.copy()
        mosaic[:8, :] = frame.white[0]
        frames["G"] = replace(frame, mosaic=mosaic)
        region = (0.25, 0.25, 0.75, 0.75)
        full = measure_triplet(frames, region)
        roi = measure_triplet(frames, region, retained_region=region)
        self.assertEqual(full["imbalance_percent"], roi["imbalance_percent"])
        self.assertTrue(full["full_exposure_risk"])
        self.assertFalse(full["exposure_safe"])
        self.assertTrue(roi["full_exposure_risk"])
        self.assertTrue(roi["exposure_safe"])
        self.assertEqual(roi["readings"][1]["capture"]["clipped_count"], 0)
        self.assertGreater(roi["readings"][1]["full_capture"]["clipped_count"], 0)
        self.assertEqual(reference_recovery_channels(full), ())

    def test_roi_saturation_suggests_lowering_affected_lamp_only(self):
        frames = synthetic_triplet((640, 640, 640))
        frame = frames["B"]
        frames["B"] = replace(frame, mosaic=np.full_like(frame.mosaic, frame.white[0]))
        region = (0.25, 0.25, 0.75, 0.75)
        report = measure_triplet(frames, region, retained_region=region)
        self.assertFalse(report["exposure_safe"])
        affected = reference_recovery_channels(report)
        self.assertEqual(affected, ("B",))
        self.assertEqual(lower_clipped_lights((640, 640, 640), affected, pwm=True), (640, 640, 511))


class SolverTests(unittest.TestCase):
    def test_bounds_and_remeasured_improvement(self):
        counts = (640, 640, 640)
        signals = (0.544, 0.416, 0.3136)
        proposed = next_compares(counts, [signals], signals, {counts}, 1.0, prefer_fine=True)
        self.assertNotEqual(proposed, counts)
        self.assertTrue(all(abs(current - other) <= 80 for current, other in zip(counts, proposed)))
        prediction = tuple(signal * other / current for signal, current, other in zip(signals, counts, proposed))
        self.assertLess(relative_error(prediction)[2], relative_error(signals)[2])

    def test_all_candidates_with_insufficient_headroom_are_refused(self):
        counts = (640, 640, 640)
        signals = (0.55, 0.42, 0.3136)
        peaks = (1.4, 1.4, 1.4)
        self.assertIsNone(next_compares(counts, [signals], peaks, {counts}, 1.0, prefer_fine=True))

    def test_slope_requires_multiple_distinct_levels_and_cross_validation(self):
        counts = (500, 620, 780, 980, 1250)
        def history(exponent):
            return [((c,) * 3, ((c / 1250) ** exponent,) * 3) for c in counts]
        self.assertEqual(_validated_pwm_slope(history(1.4)[:2], 0), 1.0)
        self.assertEqual(_validated_pwm_slope(history(1.0), 0), 1.0)
        self.assertGreater(_validated_pwm_slope(history(1.4), 0), 1.25)


class ConfirmationTests(unittest.TestCase):
    def test_three_fresh_rounds_after_tuning_and_reset_on_failure(self):
        state = StableConfirmation()
        counts = (843, 694, 932)
        inputs = dict(exposure_safe=True, shutter=0.05, extra_settle=0.24)
        for error, expected in zip((0.536924, 0.774031, 0.615873, 0.307018), range(4)):
            state = state.observe(counts, error, **inputs)
            self.assertEqual(state.streak, expected)
            self.assertEqual(state.passed, expected == 3)
        for error, exposure, shutter, settle in ((1.00001, True, 0.05, 0.24), (0.2, False, 0.05, 0.24),
                                                  (0.2, True, 0.04, 0.24), (0.2, True, 0.05, 0.0)):
            self.assertEqual(state.observe(counts, error, exposure_safe=exposure, shutter=shutter,
                                           extra_settle=settle), StableConfirmation())


if __name__ == "__main__":
    unittest.main()
