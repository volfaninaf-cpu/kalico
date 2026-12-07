"""Experimental Creator 5 thermal protection policy.

This module is intended for offline development and testing.
It is not yet integrated with the printer heater controller.
"""

from __future__ import annotations

import math
import threading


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
    """Maintain a thread-safe latched thermal fault."""

    def __init__(self):
        self._lock = threading.Lock()
        self._reason = None

    @property
    def latched(self) -> bool:
        """Return whether a thermal fault has been latched."""
        with self._lock:
            return self._reason is not None

    @property
    def reason(self) -> str | None:
        """Return the original thermal fault reason."""
        with self._lock:
            return self._reason

    def trip(self, reason: object) -> None:
        """Latch a thermal fault and preserve its first reason."""
        if not isinstance(reason, str) or not reason.strip():
            reason = "Unknown thermal fault"

        with self._lock:
            if self._reason is None:
                self._reason = reason


class ThermalGuard:
    """Consolidate experimental thermal protection decisions.

    This component is intended for offline testing.
    It does not directly control heater power or initiate shutdown.
    """

    def __init__(
        self,
        *,
        min_temp: float,
        max_temp: float,
        max_age: float,
    ):
        if not math.isfinite(min_temp):
            raise ValueError("Minimum temperature must be finite")

        if not math.isfinite(max_temp):
            raise ValueError("Maximum temperature must be finite")

        if min_temp >= max_temp:
            raise ValueError(
                "Minimum temperature must be below maximum temperature"
            )

        if not math.isfinite(max_age) or max_age <= 0.0:
            raise ValueError("Maximum sensor age must be finite and positive")

        self._min_temp = min_temp
        self._max_temp = max_temp
        self._max_age = max_age
        self._latch = ThermalFaultLatch()
        self._lock = threading.Lock()

    @property
    def fault_latched(self) -> bool:
        """Return the current latched fault state."""
        return self._latch.latched

    @property
    def fault_reason(self) -> str | None:
        """Return the original thermal fault reason."""
        return self._latch.reason

    def evaluate(
        self,
        *,
        temperature: float,
        sample_time: float | None,
        current_time: float,
        heating_active: bool,
    ) -> bool:
        """Evaluate whether sensor conditions permit heating."""

        with self._lock:
            valid = sensor_temperature_valid(
                temperature,
                self._min_temp,
                self._max_temp,
            )

            fresh = sensor_reading_fresh(
                sample_time=sample_time,
                current_time=current_time,
                max_age=self._max_age,
            )

            if heating_active:
                if not valid:
                    self._latch.trip("Invalid sensor temperature")
                elif not fresh:
                    self._latch.trip("Stale sensor reading")

            return sensor_allows_heating(
                temperature=temperature,
                sensor_valid=valid,
                sensor_fresh=fresh,
                fault_latched=self._latch.latched,
            )

    def authorize_target(
        self,
        *,
        target_temp: float,
        temperature: float,
        sample_time: float | None,
        current_time: float,
        heating_active: bool,
    ) -> bool:
        """Evaluate an experimental heater target request."""

        # A request to turn off a heater is always permitted.
        # This does not clear an existing latched fault.
        if target_temp == 0.0:
            return True

        sensor_allowed = self.evaluate(
            temperature=temperature,
            sample_time=sample_time,
            current_time=current_time,
            heating_active=heating_active,
        )

        if not math.isfinite(target_temp):
            return False

        if target_temp < 0.0:
            return False

        if not sensor_temperature_valid(
            target_temp,
            self._min_temp,
            self._max_temp,
        ):
            return False

        return sensor_allowed


class ThermalSensorMonitor:
    """Retain sensor readings for independent thermal checks.

    This component is intended for offline development.
    It does not schedule timers or directly control heater power.
    """

    def __init__(self, guard: ThermalGuard):
        self._guard = guard
        self._lock = threading.Lock()
        self._temperature = float("nan")
        self._sample_time = None
        self._last_valid_timestamp = None
        self._last_confirmed_timestamp = None

    @property
    def fault_latched(self) -> bool:
        """Return the current latched fault state."""
        return self._guard.fault_latched

    @property
    def fault_reason(self) -> str | None:
        """Return the original thermal fault reason."""
        return self._guard.fault_reason

    def record_sample(
        self,
        *,
        temperature: float,
        sample_time: float,
        received_time: float | None = None,
    ) -> None:
        """Retain the latest sensor reading."""

        with self._lock:
            if not math.isfinite(sample_time):
                self._temperature = temperature
                self._sample_time = None
                return

            # Validate the timestamp against the receipt clock
            # before modifying chronological history.
            if received_time is not None:
                if (
                    not math.isfinite(received_time)
                    or sample_time > received_time
                ):
                    self._temperature = temperature
                    self._sample_time = None
                    return

            if self._last_valid_timestamp is not None:
                if sample_time < self._last_valid_timestamp:
                    return

                if sample_time == self._last_valid_timestamp:
                    if temperature != self._temperature:
                        self._temperature = float("nan")
                    return

            self._temperature = temperature
            self._sample_time = sample_time
            self._last_valid_timestamp = sample_time

            if received_time is not None:
                self._last_confirmed_timestamp = sample_time

    def check(
        self,
        *,
        current_time: float,
        heating_active: bool,
    ) -> bool:
        """Evaluate the retained reading independently."""

        with self._lock:
            if self._last_valid_timestamp is not None and math.isfinite(
                current_time
            ):
                if self._last_valid_timestamp > current_time:
                    self._sample_time = None
                    self._last_valid_timestamp = self._last_confirmed_timestamp
                elif self._sample_time is not None:
                    self._last_confirmed_timestamp = self._sample_time

            return self._guard.evaluate(
                temperature=self._temperature,
                sample_time=self._sample_time,
                current_time=current_time,
                heating_active=heating_active,
            )
