"""Experimental Creator 5 thermal protection policy.

This module is intended for offline development and testing.
It is not yet integrated with the printer heater controller.
"""

from __future__ import annotations

import math


def sensor_allows_heating(
    *,
    temperature: float,
    sensor_valid: bool,
    sensor_fresh: bool,
    fault_latched: bool,
) -> bool:
    """Determine whether sensor conditions permit heating."""

    if fault_latched:
        return False

    if not sensor_valid:
        return False

    if not sensor_fresh:
        return False

    if not math.isfinite(temperature):
        return False

    return True


def sensor_temperature_valid(
    temperature: float,
    min_temp: float,
    max_temp: float,
) -> bool:
    """Check whether a temperature is within valid limits."""

    if not all(
        math.isfinite(value) for value in (temperature, min_temp, max_temp)
    ):
        return False

    if min_temp >= max_temp:
        return False

    return min_temp <= temperature <= max_temp


def sensor_reading_fresh(
    *,
    sample_time: float | None,
    current_time: float,
    max_age: float,
) -> bool:
    """Check whether a sensor reading is recent enough."""

    if sample_time is None:
        return False

    if not all(
        math.isfinite(value) for value in (sample_time, current_time, max_age)
    ):
        return False

    if max_age <= 0.0:
        return False

    age = current_time - sample_time

    return 0.0 <= age <= max_age


class ThermalFaultLatch:
    """Maintain a latched thermal fault for offline evaluation."""

    def __init__(self):
        self._reason = None

    @property
    def latched(self) -> bool:
        """Return whether a thermal fault has been latched."""
        return self._reason is not None

    @property
    def reason(self) -> str | None:
        """Return the original thermal fault reason."""
        return self._reason

    def trip(self, reason: str) -> None:
        """Latch a thermal fault and preserve its first reason."""
        if not self.latched:
            self._reason = reason
