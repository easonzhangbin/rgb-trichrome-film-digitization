"""Numerical excerpts from rgb_light_balance.py. See CODE_PROVENANCE.md."""

# SPDX-License-Identifier: GPL-3.0-only

from __future__ import annotations


from dataclasses import dataclass
import math

import numpy as np


CHANNELS = ("R", "G", "B")
MIN_SAMPLES = 64
MIN_SIGNAL = 0.01
WEAK_REFERENCE_ISSUE = "片基信号过弱，暂不估算。"
RAW_NEAR_LIMIT = 0.998
MAX_SATURATION_FRACTION = 0.002
MAX_SPATIAL_RANGE = 0.15
BRIGHT_TAIL_WARNING = 0.15
DEFAULT_REGION = (0.4, 0.4, 0.6, 0.6)
FULL_REGION = (0.0, 0.0, 1.0, 1.0)


def checked_region(region):
    """Fractions in the standard-cropped, unrotated RAW sensor canvas."""
    if not isinstance(region, (tuple, list)) or len(region) != 4:
        raise ValueError("请选择有效片基范围。")
    if any(isinstance(v, bool) or not isinstance(v, (int, float, np.number)) for v in region):
        raise ValueError("片基范围须为有限数值。")
    x0, y0, x1, y1 = (float(v) for v in region)
    if not all(math.isfinite(v) for v in (x0, y0, x1, y1)) or not (
        0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1
    ):
        raise ValueError("片基范围超出 RAW 画面。")
    return x0, y0, x1, y1


def region_pixels(region, width, height):
    x0, y0, x1, y1 = checked_region(region)
    left, top = int(math.floor(x0 * width)), int(math.floor(y0 * height))
    right = min(width, max(left + 1, int(math.ceil(x1 * width))))
    bottom = min(height, max(top + 1, int(math.ceil(y1 * height))))
    return left, top, right, bottom


@dataclass(frozen=True)
class RawExposure:
    limit_signal: float | None
    sample_count: int
    near_count: int
    clipped_count: int
    risk: bool
    channel_limits: tuple[dict, ...]
    peak_signal: float | None = None


def _sample_patches(mosaic, colors, region):
    mosaic, colors = np.asarray(mosaic), np.asarray(colors)
    if mosaic.ndim != 2 or colors.shape != mosaic.shape or not mosaic.size:
        raise ValueError("需要包含原始感光点数据的相机 RAW。")
    height, width = mosaic.shape
    x0, y0, x1, y1 = region_pixels(region, width, height)
    return mosaic[y0:y1, x0:x1], colors[y0:y1, x0:x1]


def _linearize_cfa(values, index, black, white):
    lo, hi = float(black[index]), float(white[index])
    if not math.isfinite(lo) or not math.isfinite(hi) or hi <= lo:
        raise ValueError("RAW 的感光通道黑白电平元数据无效。")
    values = values.astype(np.float32, copy=False)
    values -= lo
    values /= hi - lo
    if not np.isfinite(values).all():
        raise ValueError("RAW 样本含有无效数值。")
    return values


def _linear_cfa_planes(patch, pattern, black, white):
    limit = min(len(black), len(white))
    if pattern.dtype == np.uint8 and pattern.size and limit <= 4:
        # A small CFA channel table can be scanned without sorting every photosite index.
        positions = range(int(pattern.min()), int(pattern.max()) + 1)
    else:
        positions = np.unique(pattern)
    for position in positions:
        index = int(position)
        if index != position or not 0 <= index < limit:
            raise ValueError("RAW 的感光通道黑白电平元数据不完整。")
        mask = pattern == position
        values = patch[mask]
        if not values.size:
            continue
        yield index, mask, _linearize_cfa(values, index, black, white)


def _cfa_limit(position, values, *, overwrite=False):
    count = int(values.size)
    near = int(np.count_nonzero(values >= RAW_NEAR_LIMIT))
    clipped = int(np.count_nonzero(values >= 1.0))
    peak = float(np.max(values))
    p999 = float(np.percentile(values, 99.9, overwrite_input=overwrite))
    near_fraction = near / count
    return dict(position=position, p999=p999, peak=peak, sample_count=count,
                saturation_fraction=near_fraction, near_count=near, clipped_count=clipped,
                risk=p999 >= RAW_NEAR_LIMIT or near_fraction > MAX_SATURATION_FRACTION)


def _summarize_raw(limits):
    return RawExposure(
        limit_signal=max((item["p999"] for item in limits), default=None),
        sample_count=sum(item["sample_count"] for item in limits),
        near_count=sum(item["near_count"] for item in limits),
        clipped_count=sum(item["clipped_count"] for item in limits),
        risk=any(item["risk"] for item in limits),
        channel_limits=tuple(limits),
        peak_signal=max((item["peak"] for item in limits), default=None),
    )


def _measure_raw_exposure(mosaic, colors, black, white, region):
    patch, pattern = _sample_patches(mosaic, colors, region)
    if (patch.dtype == np.uint16 and pattern.dtype == np.uint8
            and patch.size >= 1024 * 1024 and min(patch.shape) >= 2):
        # A large Bayer patch can avoid allocating a full mask for each CFA site.
        # Verify every stripe before using its stride, even in a cropped region.
        offsets = {int(pattern[row, column]): (row, column)
                   for row in range(2) for column in range(2)}
        if len(offsets) == 4 and max(offsets) < min(len(black), len(white)):
            planes = [(index, patch[row::2, column::2], pattern[row::2, column::2])
                      for index, (row, column) in sorted(offsets.items())]
            if all(positions.min() == index == positions.max() for index, _, positions in planes):
                return _summarize_raw([
                    _cfa_limit(index, _linearize_cfa(values, index, black, white).ravel(), overwrite=True)
                    for index, values, _ in planes
                ])
    limits = [_cfa_limit(index, values, overwrite=True)
              for index, _, values in _linear_cfa_planes(patch, pattern, black, white)]
    return _summarize_raw(limits)


def _joined_samples(planes):
    if len(planes) == 1:
        return planes[0]
    return np.concatenate(planes) if planes else np.empty(0, np.float32)


def measure_cfa(mosaic, colors, black, white, positions, region=FULL_REGION, *, gain=None):
    """Measure actual photosites, including both green sites, without interpolation."""
    patch, pattern = _sample_patches(mosaic, colors, region)
    if gain is not None:
        gain = np.asarray(gain)
        if (gain.shape != patch.shape or gain.dtype.kind != "f"
                or not np.isfinite(gain).all() or np.any(gain <= 0)):
            raise ValueError("片基平场增益必须对应选区的每个传感器位置，且为有限正值。")
    selected = set(positions)
    if any(not 0 <= pos < min(len(black), len(white)) for pos in selected):
        raise ValueError("RAW 的黑白电平元数据不完整。")
    parts = []
    raw_parts = []
    raw_limits = []
    normalized = np.full(patch.shape, np.nan, dtype=np.float32)
    for index, mask, values in _linear_cfa_planes(patch, pattern, black, white):
        if index in selected:
            raw_parts.append(values)
            if gain is not None:
                with np.errstate(over="ignore", invalid="ignore"):
                    corrected = values * gain[mask]
                parts.append(corrected)
                normalized[mask] = corrected
            else:
                normalized[mask] = values
        # The spatial sample is already copied, so the percentile can
        # partition this photosite array in place without changing its geometry.
        raw_limits.append(_cfa_limit(index, values, overwrite=True))
    raw_samples = _joined_samples(raw_parts)
    samples = _joined_samples(parts) if parts else raw_samples
    raw_median, raw_signal = (np.percentile(raw_samples, (50, 99.9), overwrite_input=True)
                              if raw_samples.size else (None, None))
    raw_metadata = dict(raw_median=float(raw_median) if raw_median is not None else None,
                        raw_signal=float(raw_signal) if raw_signal is not None else None,
                        raw_limit_signal=max((item["p999"] for item in raw_limits), default=None),
                        raw_saturation_fraction=max((item["saturation_fraction"] for item in raw_limits), default=0.),
                        raw_channel_limits=tuple(raw_limits))
    issues = []
    if samples.size < MIN_SAMPLES:
        return dict(sample_count=int(samples.size), signal=None, median=None, saturation_fraction=0.0,
                    uniformity_range=None, issues=("片基样本过少，请稍微放大片基框。",), **raw_metadata)
    if gain is not None and not np.isfinite(samples).all():
        raise ValueError("RAW 片基样本含有无效数值。")
    median, signal = map(float, np.percentile(samples, (50, 99.9), overwrite_input=True)
                         if gain is not None else (raw_median, raw_signal))
    saturation = sum(item["near_count"] for item in raw_limits if item["position"] in selected) / raw_samples.size
    if min(median, raw_median) < MIN_SIGNAL:
        issues.append(WEAK_REFERENCE_ISSUE)
    if any(item["risk"] and item["position"] in selected for item in raw_limits):
        issues.append("片基量区接近或达到原始 RAW 上限。")
    elif any(item["risk"] for item in raw_limits):
        issues.append("片基量区的其他 CFA 感光通道接近或达到原始 RAW 上限。")
    tiles = []
    for rows in np.array_split(normalized, 3, axis=0):
        for tile in np.array_split(rows, 3, axis=1):
            valid = tile[np.isfinite(tile)]
            if valid.size >= 4:
                tiles.append(float(np.median(valid)))
    spatial_range = (max(tiles) - min(tiles)) / median if tiles and median > 0 else None
    bright_tail = (signal - median) / median if median > 0 else None
    warnings = []
    if spatial_range is None or spatial_range > MAX_SPATIAL_RANGE:
        issues.append("片基量区的空间差异过大。请检查画面、齿孔、文字和阴影。")
    if bright_tail is not None and bright_tail > BRIGHT_TAIL_WARNING:
        warnings.append("亮尾偏高。请查看量区是否含灰尘、亮斑或透光边缘。")
    uniformity = max(spatial_range, bright_tail) if spatial_range is not None else None
    return dict(sample_count=int(samples.size), signal=signal, median=median,
                saturation_fraction=saturation, uniformity_range=uniformity, issues=tuple(issues),
                spatial_range=spatial_range, bright_tail=bright_tail, warnings=tuple(warnings), **raw_metadata)
