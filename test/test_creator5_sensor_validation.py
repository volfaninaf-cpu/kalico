"""Offline tests for Creator 5 sensor validation."""

import pytest

from klippy.extras.creator5_thermal_guard import (
    sensor_reading_fresh,
    sensor_temperature_valid,
)

# Illustrative test limits only.
# These are not approved printer configuration values.
MIN_TEMP = 0.0
MAX_TEMP = 350.0
MAX_AGE = 1.0


@pytest.mark.parametrize(
    "temperature",
    [0.0, 20.0, 25.0, 60.0, 220.0, 350.0],
)
def test_valid_temperature(temperature):
    assert sensor_temperature_valid(temperature, MIN_TEMP, MAX_TEMP)


@pytest.mark.parametrize(
    "temperature",
    [
        -109.28,
        -1.0,
        351.0,
        5442.72,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_temperature(temperature):
    assert not sensor_temperature_valid(temperature, MIN_TEMP, MAX_TEMP)


@pytest.mark.parametrize("age", [0.0, 0.3, 0.6, 1.0])
def test_fresh_sensor_reading(age):
    assert sensor_reading_fresh(
        sample_time=100.0,
        current_time=100.0 + age,
        max_age=MAX_AGE,
    )


@pytest.mark.parametrize("age", [1.1, 2.0, 7.0, 60.0])
def test_stale_sensor_reading(age):
    assert not sensor_reading_fresh(
        sample_time=100.0,
        current_time=100.0 + age,
        max_age=MAX_AGE,
    )


def test_missing_sensor_reading():
    assert not sensor_reading_fresh(
        sample_time=None,
        current_time=100.0,
        max_age=MAX_AGE,
    )


def test_future_sensor_timestamp():
    assert not sensor_reading_fresh(
        sample_time=101.0,
        current_time=100.0,
        max_age=MAX_AGE,
    )


@pytest.mark.parametrize(
    "timestamp",
    [float("nan"), float("inf"), float("-inf")],
)
def test_invalid_sensor_timestamp(timestamp):
    assert not sensor_reading_fresh(
        sample_time=timestamp,
        current_time=100.0,
        max_age=MAX_AGE,
    )
