"""Required behavior for Creator 5 thermal protection.

These tests describe a proposed offline safety policy.
They do not validate physical heater shutdown.
"""

import pytest

from klippy.extras.creator5_thermal_guard import (
    sensor_allows_heating,
)


@pytest.mark.parametrize("temperature", [20.0, 25.0, 60.0, 220.0])
def test_healthy_sensor_allows_heating(temperature):
    assert sensor_allows_heating(
        temperature=temperature,
        sensor_valid=True,
        sensor_fresh=True,
        fault_latched=False,
    )


def test_disconnected_sensor_blocks_heating():
    assert not sensor_allows_heating(
        temperature=-109.28,
        sensor_valid=False,
        sensor_fresh=True,
        fault_latched=False,
    )


def test_stale_sensor_blocks_heating():
    assert not sensor_allows_heating(
        temperature=25.0,
        sensor_valid=True,
        sensor_fresh=False,
        fault_latched=False,
    )


@pytest.mark.parametrize(
    "temperature",
    [float("nan"), float("inf"), float("-inf")],
)
def test_nonfinite_temperature_blocks_heating(temperature):
    assert not sensor_allows_heating(
        temperature=temperature,
        sensor_valid=True,
        sensor_fresh=True,
        fault_latched=False,
    )


def test_latched_fault_blocks_heating_after_reconnection():
    assert not sensor_allows_heating(
        temperature=25.0,
        sensor_valid=True,
        sensor_fresh=True,
        fault_latched=True,
    )
