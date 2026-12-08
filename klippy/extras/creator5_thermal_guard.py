"""Experimental Creator 5 thermal protection policy.

This module is intended for offline development and testing.
It is not yet integrated with the printer heater controller.
"""

from __future__ import annotations

import math
import threading
from contextlib import contextmanager


def _is_finite_number(value: object) -> bool:
    """Accept only finite built-in numeric values."""

    if type(value) not in (int, float):
        return False

    try:
        return math.isfinite(value)
    except OverflowError:
        return False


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

    if not _is_finite_number(temperature):
        return False

    return True


def sensor_temperature_valid(
    temperature: float,
    min_temp: float,
    max_temp: float,
) -> bool:
    """Check whether a temperature is within valid limits."""

    if not all(
        _is_finite_number(value) for value in (temperature, min_temp, max_temp)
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

    if not all(
        _is_finite_number(value)
        for value in (sample_time, current_time, max_age)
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
        if not _is_finite_number(min_temp):
            raise ValueError("Minimum temperature must be finite")

        if not _is_finite_number(max_temp):
            raise ValueError("Maximum temperature must be finite")

        if min_temp >= max_temp:
            raise ValueError(
                "Minimum temperature must be below maximum temperature"
            )

        if not _is_finite_number(max_age) or max_age <= 0.0:
            raise ValueError("Maximum sensor age must be finite and positive")

        self._min_temp = min_temp
        self._max_temp = max_temp
        self._max_age = max_age
        self._latch = ThermalFaultLatch()
        self._lock = threading.RLock()
        self._calibration_depth = 0

    @property
    def fault_latched(self) -> bool:
        """Return the current latched fault state."""
        return self._latch.latched

    @property
    def fault_reason(self) -> str | None:
        """Return the original thermal fault reason."""
        return self._latch.reason

    def temperature_valid(self, temperature: float) -> bool:
        """Validate a temperature against configured limits."""
        return sensor_temperature_valid(
            temperature,
            self._min_temp,
            self._max_temp,
        )

    def latch_sensor_fault(self, reason: str) -> None:
        """Latch a retained sensor fault."""
        with self._lock:
            self._latch.trip(reason)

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
            if not isinstance(heating_active, bool):
                self._latch.trip("Invalid heating state")
                return False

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

    @property
    def calibration_active(self) -> bool:
        """Return whether heater-off calibration is active."""
        with self._lock:
            return self._calibration_depth > 0

    @contextmanager
    def heater_off_calibration(self):
        """Inhibit positive heater requests during calibration."""
        with self._lock:
            self._calibration_depth += 1

        try:
            yield
        finally:
            with self._lock:
                self._calibration_depth -= 1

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

        with self._lock:
            target_valid = _is_finite_number(target_temp)

            if target_valid and target_temp == 0.0:
                return True

            sensor_allowed = self.evaluate(
                temperature=temperature,
                sample_time=sample_time,
                current_time=current_time,
                heating_active=heating_active,
            )

            if not target_valid:
                return False

            if target_temp < 0.0:
                return False

            if not self.temperature_valid(target_temp):
                return False

            if self._calibration_depth != 0:
                return False

            return sensor_allowed

    def authorize_power(
        self,
        *,
        requested_power: float,
        max_power: float,
        temperature: float,
        sample_time: float | None,
        current_time: float,
        heating_active: bool,
    ) -> bool:
        """Evaluate an experimental heater power request."""

        with self._lock:
            power_valid = _is_finite_number(requested_power)

            if power_valid and requested_power == 0.0:
                return True

            sensor_allowed = self.evaluate(
                temperature=temperature,
                sample_time=sample_time,
                current_time=current_time,
                heating_active=heating_active,
            )

            if not power_valid:
                return False

            if not _is_finite_number(max_power):
                return False

            if not 0.0 < max_power <= 1.0:
                return False

            if not 0.0 < requested_power <= max_power:
                return False

            if self._calibration_depth != 0:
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
        self._last_reference_time = None
        self._last_heating_active = None
        self._pending_fault_reason = None

    @property
    def fault_latched(self) -> bool:
        """Return the current latched fault state."""
        return self._guard.fault_latched

    @property
    def fault_reason(self) -> str | None:
        """Return the original thermal fault reason."""
        return self._guard.fault_reason

    def _retain_fault(self, reason: str) -> None:
        """Preserve the first pending fault under the monitor lock."""
        if self._pending_fault_reason is None:
            self._pending_fault_reason = reason

    def _accept_reference_time(
        self,
        reference_time: float | None,
    ) -> bool:
        """Validate reference time while holding the monitor lock."""

        if not _is_finite_number(reference_time):
            return False

        if (
            self._last_reference_time is not None
            and reference_time < self._last_reference_time
        ):
            return False

        self._last_reference_time = reference_time
        return True

    def record_sample(
        self,
        *,
        temperature: float,
        sample_time: float,
        received_time: float | None,
    ) -> None:
        """Validate and retain the latest sensor reading.

        Sample and receipt timestamps must use the same
        clock domain.
        """

        with self._lock:
            if not self._guard.temperature_valid(temperature):
                self._retain_fault("Invalid sensor temperature")

            if not _is_finite_number(temperature):
                temperature = float("nan")

            if (
                not self._accept_reference_time(received_time)
                or not _is_finite_number(sample_time)
                or sample_time > received_time
            ):
                self._retain_fault("Stale sensor reading")
                self._temperature = temperature
                self._sample_time = None
                return

            if self._last_valid_timestamp is not None:
                if sample_time < self._last_valid_timestamp:
                    return

                if sample_time == self._last_valid_timestamp:
                    if temperature != self._temperature:
                        self._retain_fault("Invalid sensor temperature")
                        self._temperature = float("nan")
                    return

            self._temperature = temperature
            self._sample_time = sample_time
            self._last_valid_timestamp = sample_time

    def check(
        self,
        *,
        current_time: float,
        heating_active: bool,
    ) -> bool:
        """Evaluate the retained reading independently."""

        with self._lock:
            if not self._accept_reference_time(current_time):
                self._sample_time = None

            if self._pending_fault_reason is not None:
                if self._last_heating_active is True or heating_active is True:
                    self._guard.latch_sensor_fault(self._pending_fault_reason)

            allowed = self._guard.evaluate(
                temperature=self._temperature,
                sample_time=self._sample_time,
                current_time=current_time,
                heating_active=heating_active,
            )

            if isinstance(heating_active, bool):
                if not heating_active and allowed:
                    self._pending_fault_reason = None

                self._last_heating_active = heating_active

            return allowed
