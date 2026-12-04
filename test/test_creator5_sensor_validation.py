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


@pytest.mark.parametrize(
    "min_temp,max_temp",
    [
        (350.0, 0.0),
        (25.0, 25.0),
        (float("nan"), 350.0),
        (0.0, float("nan")),
        (float("-inf"), 350.0),
        (0.0, float("inf")),
    ],
)
def test_invalid_temperature_limits(min_temp, max_temp):
    assert not sensor_temperature_valid(25.0, min_temp, max_temp)


@pytest.mark.parametrize(
    "max_age",
    [
        0.0,
        -1.0,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_freshness_limits(max_age):
    assert not sensor_reading_fresh(
        sample_time=100.0,
        current_time=100.3,
        max_age=max_age,
    )


@pytest.mark.parametrize(
    "current_time",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_current_timestamp(current_time):
    assert not sensor_reading_fresh(
        sample_time=100.0,
        current_time=current_time,
        max_age=1.0,
    )


def test_temperature_just_below_minimum():
    assert not sensor_temperature_valid(-0.001, 0.0, 350.0)


def test_temperature_just_above_maximum():
    assert not sensor_temperature_valid(350.001, 0.0, 350.0)


def test_reading_just_inside_freshness_limit():
    assert sensor_reading_fresh(
        sample_time=100.0,
        current_time=100.999,
        max_age=1.0,
    )


def test_reading_just_outside_freshness_limit():
    assert not sensor_reading_fresh(
        sample_time=100.0,
        current_time=101.001,
        max_age=1.0,
    )
