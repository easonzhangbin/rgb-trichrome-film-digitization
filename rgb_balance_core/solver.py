"""Numerical excerpts from rgb_balance_precision_session.py. See CODE_PROVENANCE.md."""

# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Eason Zhang / easonzhangbin. See LICENSE-S1H-MIT.txt.

from itertools import product
import math
from statistics import median


PWM_MAX = 1599
MAX_ROUNDS = 10
STABLE_FAST_MAX_ROUNDS = 20
MAX_COMPARE_STEP = 80
MIN_FIT_SPAN = 16
MIN_LOG_FIT_SPAN = math.log(1.08)
SLOPE_PRIOR_WEIGHT = 0.05 ** 2
MIN_VALIDATION_GAIN = 0.004


def nominal_levels(compares):
    return tuple((count + 1) // 16 if (count + 1) % 16 == 0 else (count + 1) / 16 for count in compares)


def _fit_pwm_slope(points):
    log_counts, log_signals = zip(*points)
    mean_count = sum(log_counts) / len(log_counts)
    mean_signal = sum(log_signals) / len(log_signals)
    centered_counts = [value - mean_count for value in log_counts]
    covariance = sum(x * (y - mean_signal) for x, y in zip(centered_counts, log_signals))
    slope = (covariance + SLOPE_PRIOR_WEIGHT) / (
        sum(x * x for x in centered_counts) + SLOPE_PRIOR_WEIGHT
    )
    return max(0.5, min(1.5, slope))


def _validated_pwm_slope(history, index):
    """Use a fitted slope only when it predicts left-out PWM levels better than proportional output."""
    groups = {}
    for counts, signals in history:
        groups.setdefault(counts[index], []).append(math.log(signals[index]))
    if len(groups) < 3 or max(groups) - min(groups) < MIN_FIT_SPAN:
        return 1.0
    origin = min(groups)
    if math.log(max(groups) / origin) < MIN_LOG_FIT_SPAN:
        return 1.0

    # Equal weight per tested PWM; repeat frames improve its median and estimate noise.
    points = [(math.log(count / origin), median(values)) for count, values in groups.items()]
    scatter = [abs(value - center) for (_, center), values in zip(points, groups.values())
               if len(values) > 1 for value in values]
    linear_error = fitted_error = 0.0
    for index, (log_count, log_signal) in enumerate(points):
        training = points[:index] + points[index + 1:]
        slope = _fit_pwm_slope(training)
        linear_error += abs(log_signal - log_count - median(y - x for x, y in training))
        fitted_error += abs(log_signal - slope * log_count - median(y - slope * x for x, y in training))

    validation_gain = (linear_error - fitted_error) / len(points)
    noise = median(scatter) if scatter else 0.0
    if validation_gain <= max(MIN_VALIDATION_GAIN, 2 * noise) or fitted_error > 0.75 * linear_error:
        return 1.0
    return _fit_pwm_slope(points)


def next_compares(compares, measurements, peaks, tried, target, *, history=(), prefer_fine=False, fine_radius=1,
                  allow_lower_reference=False):
    """Score bounded PWM candidates using the current triplets and earlier verified rounds."""
    center = tuple(median(triplet[index] for triplet in measurements) for index in range(3))
    slopes = tuple(_validated_pwm_slope(history, index) for index in range(3))
    signal = median(center)
    low = tuple(max(1, count - MAX_COMPARE_STEP) for count in compares)
    high = tuple(min(PWM_MAX, count + MAX_COMPARE_STEP) for count in compares)
    ideal = tuple(max(a, min(b, round(count * (signal / value) ** (1 / slope))))
                  for count, value, slope, a, b in zip(compares, center, slopes, low, high))
    proportional = tuple(max(a, min(b, round(count * signal / value)))
                         for count, value, a, b in zip(compares, center, low, high))
    firmware = []
    fine = []
    for current, goal, proportional_goal, bottom, top in zip(compares, ideal, proportional, low, high):
        exact = {current}
        fractional = set(range(current - fine_radius, current + fine_radius + 1))
        for estimate in {goal, proportional_goal}:
            nearest = round((estimate + 1) / 16)
            exact.update(16 * point - 1 for point in range(nearest - 1, nearest + 2))
            fractional.update(range(estimate - 2, estimate + 3))
        firmware.append(sorted(count for count in exact if bottom <= count <= top and (count + 1) % 16 == 0))
        fine.append(sorted(count for count in fractional if bottom <= count <= top))

    def most_balanced(choices):
        best = None
        for candidate in product(*choices):
            if candidate == compares or candidate in tried:
                continue
            scale = tuple(proposed / previous for proposed, previous in zip(candidate, compares))
            factors = tuple(factor ** slope for factor, slope in zip(scale, slopes))
            # A learned slope can tighten, but never relax, the original RAW peak limit.
            if any(peak * max(linear, learned) >= 0.985 for peak, linear, learned in zip(peaks, scale, factors)):
                continue
            errors = []
            for triplet in measurements:
                predicted = tuple(value * factor for value, factor in zip(triplet, factors))
                reference = median(predicted)
                errors.append(100 * max(abs(value / reference - 1) for value in predicted))
            change = sum(abs(proposed - previous) for proposed, previous in zip(candidate, compares))
            result = (max(errors), change, candidate)
            if best is None or result < best:
                best = result
        return best

    exact = most_balanced(firmware)
    fractional = most_balanced(fine)
    if exact and not prefer_fine:
        actual_error = max(100 * max(abs(value / median(samples) - 1) for value in samples)
                           for samples in measurements)
        if exact[0] <= target or actual_error > 3.0:
            return exact[-1]
    if exact or fractional:
        return min(item for item in (exact, fractional) if item is not None)[-1]
    if not allow_lower_reference:
        return None

    # If matching the median would brighten a lamp past the ROI's headroom,
    # target a lower common signal and search among dimmer settings.
    safe_signal = min(value * min(1, 0.975 / peak) ** max(1, slope)
                      for value, peak, slope in zip(center, peaks, slopes))
    dimmer = []
    for count, value, slope, bottom in zip(compares, center, slopes, low):
        goal = max(bottom, min(count, round(count * (safe_signal / value) ** (1 / slope))))
        dimmer.append(range(max(bottom, goal - 2), min(count, goal + 2) + 1))
    result = most_balanced(dimmer)
    return result[-1] if result else None
