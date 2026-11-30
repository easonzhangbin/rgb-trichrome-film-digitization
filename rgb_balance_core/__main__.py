"""Run a deterministic synthetic calibration without a camera or a light board."""

# SPDX-License-Identifier: GPL-3.0-only

import json

import numpy as np

from .confirmation import StableConfirmation
from .meter import RawFrame, measure_triplet
from .solver import next_compares


def synthetic_triplet(counts):
    """Build a Bayer triplet with linear response, unequal gains and fixed levels."""
    pattern = np.tile(np.array([[0, 1], [3, 2]], dtype=np.uint8), (32, 32))
    black, white = (128,) * 4, (12288,) * 4
    response_per_count = (0.00085, 0.00065, 0.00049)
    frames = {}
    for channel, count, response in zip("RGB", counts, response_per_count):
        sites = tuple(index for index, value in enumerate("RGBG") if value == channel)
        mosaic = np.full(pattern.shape, 500, dtype=np.uint16)
        mosaic[np.isin(pattern, sites)] = round(black[0] + (white[0] - black[0]) * count * response)
        frames[channel] = RawFrame(mosaic, pattern, black, white)
    return frames


def main():
    region = (0.25, 0.25, 0.75, 0.75)
    counts = (640, 640, 640)
    seen = set()
    history = []
    confirmation = StableConfirmation()
    results = []
    for round_number in range(1, 21):
        report = measure_triplet(synthetic_triplet(counts), region)
        signals = tuple(row["median"] for row in report["readings"])
        peaks = tuple(row["full_capture"]["peak_signal"] for row in report["readings"])
        error = report["imbalance_percent"]
        confirmation = confirmation.observe(counts, error, exposure_safe=report["exposure_safe"],
                                            shutter=1 / 20, extra_settle=0.240)
        results.append(dict(round=round_number, pwm_compare=counts, normalized_medians=signals,
                            max_deviation_percent=error, confirmation_streak=confirmation.streak))
        if confirmation.passed:
            break
        if confirmation.pwm == counts:
            continue
        seen.add(counts)
        history.append((counts, signals))
        counts = next_compares(counts, [signals], peaks, seen, 1.0, history=history, prefer_fine=True, fine_radius=4)
        if counts is None:
            break
    print(json.dumps(dict(kind="synthetic", passed=confirmation.passed, rounds=results), indent=2))
    return 0 if confirmation.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
