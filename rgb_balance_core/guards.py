"""Numerical excerpts from rgb_balance_measure.py. See CODE_PROVENANCE.md."""

# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Eason Zhang / easonzhangbin. See LICENSE-S1H-MIT.txt.

import math


CHANNELS = ("R", "G", "B")


def _finite(value) -> bool:
    return type(value) in (float, int) and math.isfinite(value)


def reference_exposure_only(report):
    reference = report.get("region_xyxy_fraction")
    retained = report.get("capture_region_xyxy_fraction")
    if not all(isinstance(region, (list, tuple)) and len(region) == 4
               and all(_finite(value) for value in region) for region in (reference, retained)):
        return False
    x0, y0, x1, y1 = reference
    return 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1 and tuple(reference) == tuple(retained)


def measurement_exposure_safe(report):
    return (report.get("exposure_risk") is False
            and (reference_exposure_only(report) or report.get("full_exposure_risk") is False))


def reference_recovery_channels(report):
    if not reference_exposure_only(report) or report.get("exposure_risk") is not True:
        return ()
    readings = report["readings"]
    if tuple(row["channel"] for row in readings) != CHANNELS:
        return ()
    return tuple(row["channel"] for row in readings if (row.get("capture") or {}).get("risk") is True)


def lower_clipped_lights(levels, channels, *, pwm=False):
    # Drop the affected lamp's duty by 20% and measure again before fitting.
    offset = int(pwm)
    return tuple(max(1, (level + offset) * 4 // 5 - offset) if channel in channels else level
                 for channel, level in zip(CHANNELS, levels))
