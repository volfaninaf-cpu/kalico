"""Offline heater target and power authorization tests."""

import pytest

from klippy.extras.creator5_thermal_guard import ThermalGuard


def make_guard():
    return ThermalGuard(
        min_temp=0.0,
        max_temp=350.0,
        max_age=1.0,
    )


def healthy_reading():
    return {
        "temperature": 220.0,
        "sample_time": 100.0,
        "current_time": 100.2,
        "heating_active": True,
    }


def latch_fault(guard):
    reading = healthy_reading()
    reading["temperature"] = float("nan")
    assert not guard.evaluate(**reading)
    assert guard.fault_latched


@pytest.mark.parametrize(
    "target",
    [
        None,
        "0",
        "200",
        False,
        True,
        float("nan"),
        float("inf"),
        float("-inf"),
        10**400,
        -1.0,
        351.0,
        0j,
    ],
)
@pytest.mark.parametrize("latched", [False, True])
def test_invalid_target_denied(target, latched):
    guard = make_guard()

    if latched:
        latch_fault(guard)

    assert not guard.authorize_target(
        target_temp=target,
        **healthy_reading(),
    )
    assert guard.fault_latched is latched


@pytest.mark.parametrize(
    "power",
    [
        None,
        "0",
        "0.5",
        False,
        True,
        float("nan"),
        float("inf"),
        float("-inf"),
        10**400,
        -0.1,
        0.81,
        1.1,
        0j,
    ],
)
@pytest.mark.parametrize("latched", [False, True])
def test_invalid_power_denied(power, latched):
    guard = make_guard()

    if latched:
        latch_fault(guard)

    assert not guard.authorize_power(
        requested_power=power,
        max_power=0.8,
        **healthy_reading(),
    )
    assert guard.fault_latched is latched


@pytest.mark.parametrize("zero", [0, 0.0, -0.0])
def test_numeric_zero_permitted_after_fault(zero):
    guard = make_guard()
    latch_fault(guard)

    original_reason = guard.fault_reason

    invalid_reading = {
        "temperature": None,
        "sample_time": None,
        "current_time": None,
        "heating_active": True,
    }

    assert guard.authorize_target(
        target_temp=zero,
        **invalid_reading,
    )

    assert guard.authorize_power(
        requested_power=zero,
        max_power=0.8,
        **invalid_reading,
    )

    assert guard.fault_latched
    assert guard.fault_reason == original_reason


@pytest.mark.parametrize("power", [0.1, 0.8])
def test_valid_power_requires_healthy_guard(power):
    guard = make_guard()

    assert guard.authorize_power(
        requested_power=power,
        max_power=0.8,
        **healthy_reading(),
    )

    latch_fault(guard)

    assert not guard.authorize_power(
        requested_power=power,
        max_power=0.8,
        **healthy_reading(),
    )


@pytest.mark.parametrize(
    "field",
    ["min_temp", "max_temp", "max_age"],
)
@pytest.mark.parametrize(
    "invalid_value",
    [
        None,
        "350",
        True,
        False,
        float("nan"),
        10**400,
    ],
)
def test_malformed_guard_configuration(
    field,
    invalid_value,
):
    settings = {
        "min_temp": 0.0,
        "max_temp": 350.0,
        "max_age": 1.0,
    }
    settings[field] = invalid_value

    with pytest.raises(ValueError):
        ThermalGuard(**settings)


@pytest.mark.parametrize(
    "max_power",
    [
        0.0,
        -1.0,
        1.1,
        float("nan"),
        True,
        None,
    ],
)
def test_invalid_maximum_power_denied(max_power):
    guard = make_guard()

    assert not guard.authorize_power(
        requested_power=0.5,
        max_power=max_power,
        **healthy_reading(),
    )


@pytest.mark.parametrize(
    "request_type",
    ["target", "power"],
)
def test_invalid_request_preserves_sensor_fault_detection(
    request_type,
):
    guard = make_guard()

    reading = healthy_reading()
    reading["temperature"] = float("nan")

    if request_type == "target":
        assert not guard.authorize_target(
            target_temp=None,
            **reading,
        )
    else:
        assert not guard.authorize_power(
            requested_power=None,
            max_power=0.8,
            **reading,
        )

    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"
