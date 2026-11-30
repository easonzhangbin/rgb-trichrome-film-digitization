"""Apply the PURE RGB meter to arrays in standard-cropped RAW sensor coordinates."""

# SPDX-License-Identifier: GPL-3.0-only

from dataclasses import asdict, dataclass
from typing import Mapping

import numpy as np

from .cfa import (
    CHANNELS, FULL_REGION, _measure_raw_exposure, _summarize_raw, checked_region, measure_cfa,
)
from .guards import measurement_exposure_safe


@dataclass(frozen=True)
class RawFrame:
    """Visible CFA values and site indices, already aligned to the same RAW crop."""

    mosaic: np.ndarray
    colors: np.ndarray
    black: tuple[float, ...]
    white: tuple[float, ...]
    color_description: str = "RGBG"


def relative_error(signals):
    """Return the target median, three percent deviations and largest absolute deviation."""
    medians = np.asarray(signals, dtype=float)
    if medians.shape != (3,) or not np.isfinite(medians).all() or not np.all(medians > 0):
        raise ValueError("Three finite positive signals are required in R, G, B order.")
    # Same arithmetic and reporting precision as PURE RGB combine_readings.
    middle = float(np.median(medians))
    deviations = tuple(round(float(100 * (value / middle - 1)), 12) for value in medians)
    return middle, deviations, max(map(abs, deviations))


def measure_triplet(frames: Mapping[str, RawFrame], region, *, retained_region=FULL_REGION):
    """Measure an already verified R/G/B exposure triplet without demosaicing.

    The caller supplies three distinct, single-LED captures with the same
    exposure and crop. The array interface carries no camera or EXIF metadata.
    The report exposes ROI, retained-area and full-RAW checks separately.
    """
    if set(frames) != set(CHANNELS):
        raise ValueError("Supply exactly one RAW frame for each of R, G and B.")
    if len({frame.mosaic.shape for frame in frames.values()}) != 1:
        raise ValueError("All three frames must cover the same sensor crop.")
    region, retained_region = checked_region(region), checked_region(retained_region)
    readings = []
    for channel in CHANNELS:
        frame = frames[channel]
        positions = tuple(i for i, value in enumerate(frame.color_description.upper()) if value == channel)
        if not positions:
            raise ValueError(f"CFA has no {channel} sites.")
        args = (frame.mosaic, frame.colors, frame.black, frame.white)
        reading = measure_cfa(*args, positions, region)
        reference = _summarize_raw(reading["raw_channel_limits"])
        full = reference if region == FULL_REGION else _measure_raw_exposure(*args, FULL_REGION)
        if retained_region == region:
            retained = reference
        elif retained_region == FULL_REGION:
            retained = full
        else:
            retained = _measure_raw_exposure(*args, retained_region)
        readings.append(dict(channel=channel, **reading, reference=asdict(reference),
                             capture=asdict(retained), full_capture=asdict(full)))
    usable = all(not row["issues"] and row["median"] is not None and row["median"] > 0 for row in readings)
    target, deviations, error = (relative_error([row["median"] for row in readings]) if usable
                                 else (None, (None, None, None), None))
    report = {
        "region_xyxy_fraction": region,
        "capture_region_xyxy_fraction": retained_region,
        "readings": readings,
        "usable": usable,
        "target_signal": target,
        "deviations_percent": deviations,
        "imbalance_percent": error,
        "exposure_risk": any(row["capture"]["risk"] for row in readings),
        "full_exposure_risk": any(row["full_capture"]["risk"] for row in readings),
    }
    report["exposure_safe"] = measurement_exposure_safe(report)
    return report
