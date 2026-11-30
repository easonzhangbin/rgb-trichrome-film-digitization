"""Offline adapter for the official S1H stable-fast acceptance rule."""

# SPDX-License-Identifier: GPL-3.0-only

from __future__ import annotations


from dataclasses import dataclass
import math

from .solver import PWM_MAX

PRECISION_TARGET = 1.0
STABLE_FAST_REPEATS = 3
STABLE_FAST_SHUTTER_SECONDS = 1 / 20
STABLE_FAST_EXTRA_SETTLE_SECONDS = 0.240


@dataclass(frozen=True)
class StableConfirmation:
    """Track the first qualifying tuning round and subsequent fresh confirmations."""

    pwm: tuple[int, int, int] | None = None
    streak: int = 0

    @property
    def passed(self) -> bool:
        return self.streak >= STABLE_FAST_REPEATS

    def observe(self, counts, error, *, exposure_safe, shutter, extra_settle):
        """Observe one distinct, verified triplet after capture and exposure checks."""
        counts = tuple(counts)
        if len(counts) != 3 or any(type(count) is not int or not 1 <= count <= PWM_MAX for count in counts):
            raise ValueError("PWM counts must be three integers from 1 to 1599.")
        if (exposure_safe is not True or type(error) not in (int, float)
                or not math.isfinite(error) or not 0 <= error <= PRECISION_TARGET
                or not math.isclose(shutter, STABLE_FAST_SHUTTER_SECONDS, rel_tol=0, abs_tol=1e-6)
                or extra_settle != STABLE_FAST_EXTRA_SETTLE_SECONDS):
            return StableConfirmation()
        if counts != self.pwm:
            return StableConfirmation(counts)
        return StableConfirmation(counts, self.streak + 1)
