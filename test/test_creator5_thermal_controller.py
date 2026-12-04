"""Offline tests for the consolidated Creator 5 thermal guard."""

import pytest

from klippy.extras.creator5_thermal_guard import ThermalGuard


def make_guard():
    # Illustrative limits for offline testing only.
    return ThermalGuard(
        min_temp=0.0,
        max_temp=350.0,
        max_age=1.0,
    )


def test_initial_guard_state():
    guard = make_guard()

    assert not guard.fault_latched
    assert guard.fault_reason is None


def test_healthy_sensor_authorizes_heating():
    guard = make_guard()

    assert guard.evaluate(
        temperature=25.0,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )

    assert not guard.fault_latched


def test_disconnected_idle_sensor_blocks_heating():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )

    assert not guard.fault_latched


def test_sensor_failure_during_heating_latches():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"


def test_stale_sensor_during_heating_latches():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=220.0,
        sample_time=100.0,
        current_time=105.0,
        heating_active=True,
    )

    assert guard.fault_latched
    assert guard.fault_reason == "Stale sensor reading"


def test_reconnection_after_fault_blocks_heating():
    guard = make_guard()

    guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert not guard.evaluate(
        temperature=25.0,
        sample_time=101.0,
        current_time=101.3,
        heating_active=False,
    )

    assert guard.fault_latched


def test_idle_sensor_reconnection_allows_heating():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )

    assert guard.evaluate(
        temperature=25.0,
        sample_time=101.0,
        current_time=101.3,
        heating_active=False,
    )

    assert not guard.fault_latched


def test_missing_sample_during_heating_latches():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=220.0,
        sample_time=None,
        current_time=100.0,
        heating_active=True,
    )

    assert guard.fault_latched


def test_nonfinite_temperature_during_heating_latches():
    guard = make_guard()

    assert not guard.evaluate(
        temperature=float("nan"),
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert guard.fault_latched


def test_independent_guard_instances():
    nozzle = make_guard()
    bed = make_guard()

    nozzle.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert nozzle.fault_latched
    assert not bed.fault_latched


def test_concurrent_healthy_evaluations():
    from concurrent.futures import ThreadPoolExecutor

    guard = make_guard()

    def evaluate(_):
        return guard.evaluate(
            temperature=25.0,
            sample_time=100.0,
            current_time=100.3,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(evaluate, range(32)))

    assert all(results)
    assert not guard.fault_latched


def test_concurrent_invalid_evaluations():
    from concurrent.futures import ThreadPoolExecutor

    guard = make_guard()

    def evaluate(_):
        return guard.evaluate(
            temperature=-109.28,
            sample_time=100.0,
            current_time=100.3,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(evaluate, range(32)))

    assert not any(results)
    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"


def test_concurrent_evaluations_after_latched_fault():
    from concurrent.futures import ThreadPoolExecutor

    guard = make_guard()

    guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    def evaluate(_):
        return guard.evaluate(
            temperature=25.0,
            sample_time=101.0,
            current_time=101.3,
            heating_active=False,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(evaluate, range(32)))

    assert not any(results)
    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"


def test_concurrent_mixed_sensor_evaluations():
    from concurrent.futures import ThreadPoolExecutor

    guard = make_guard()
    temperatures = [25.0, -109.28] * 16

    def evaluate(temperature):
        return guard.evaluate(
            temperature=temperature,
            sample_time=100.0,
            current_time=100.3,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(evaluate, temperatures))

    for temperature, result in zip(temperatures, results):
        if temperature == -109.28:
            assert not result

    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"

    assert not guard.evaluate(
        temperature=25.0,
        sample_time=101.0,
        current_time=101.3,
        heating_active=False,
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
def test_guard_rejects_invalid_temperature_limits(min_temp, max_temp):
    with pytest.raises(ValueError):
        ThermalGuard(
            min_temp=min_temp,
            max_temp=max_temp,
            max_age=1.0,
        )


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
def test_guard_rejects_invalid_freshness_limit(max_age):
    with pytest.raises(ValueError):
        ThermalGuard(
            min_temp=0.0,
            max_temp=350.0,
            max_age=max_age,
        )


def test_guard_accepts_valid_configuration():
    guard = ThermalGuard(
        min_temp=0.0,
        max_temp=350.0,
        max_age=1.0,
    )

    assert not guard.fault_latched
    assert guard.fault_reason is None


@pytest.mark.parametrize(
    "temperature,sample_time",
    [
        (25.0, 100.0),
        (-109.28, 100.0),
        (220.0, 90.0),
        (25.0, None),
        (float("nan"), 100.0),
        (float("inf"), 100.0),
    ],
)
def test_heater_off_request_always_permitted(temperature, sample_time):
    guard = make_guard()

    assert guard.authorize_target(
        target_temp=0.0,
        temperature=temperature,
        sample_time=sample_time,
        current_time=100.3,
        heating_active=False,
    )


def test_heater_off_permitted_after_latched_fault():
    guard = make_guard()

    guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert guard.fault_latched

    assert guard.authorize_target(
        target_temp=0.0,
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"


def test_positive_target_with_healthy_sensor():
    guard = make_guard()

    assert guard.authorize_target(
        target_temp=220.0,
        temperature=25.0,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )


def test_positive_target_with_disconnected_sensor():
    guard = make_guard()

    assert not guard.authorize_target(
        target_temp=220.0,
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )


def test_positive_target_after_latched_fault():
    guard = make_guard()

    guard.evaluate(
        temperature=-109.28,
        sample_time=100.0,
        current_time=100.3,
        heating_active=True,
    )

    assert not guard.authorize_target(
        target_temp=220.0,
        temperature=25.0,
        sample_time=101.0,
        current_time=101.3,
        heating_active=False,
    )

    assert guard.fault_latched


@pytest.mark.parametrize(
    "target_temp",
    [
        -1.0,
        351.0,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_invalid_heater_target_denied(target_temp):
    guard = make_guard()

    assert not guard.authorize_target(
        target_temp=target_temp,
        temperature=25.0,
        sample_time=100.0,
        current_time=100.3,
        heating_active=False,
    )
