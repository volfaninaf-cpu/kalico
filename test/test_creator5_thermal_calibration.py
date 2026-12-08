"""Offline heater-off calibration protection tests."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from klippy.extras.creator5_thermal_guard import ThermalGuard


def make_guard():
    return ThermalGuard(
        min_temp=0.0,
        max_temp=350.0,
        max_age=1.0,
    )


def authorize(guard, request_type, value, **overrides):
    reading = {
        "temperature": 25.0,
        "sample_time": 100.0,
        "current_time": 100.2,
        "heating_active": False,
    }
    reading.update(overrides)

    if request_type == "target":
        return guard.authorize_target(
            target_temp=value,
            **reading,
        )

    return guard.authorize_power(
        requested_power=value,
        max_power=0.8,
        **reading,
    )


def positive_request(request_type):
    return 200.0 if request_type == "target" else 0.5


@pytest.mark.parametrize("request_type", ["target", "power"])
def test_nested_calibration_inhibition(request_type):
    guard = make_guard()
    value = positive_request(request_type)

    assert not guard.calibration_active
    assert authorize(guard, request_type, value)

    with guard.heater_off_calibration():
        assert guard.calibration_active
        assert not authorize(guard, request_type, value)

        with guard.heater_off_calibration():
            assert guard.calibration_active
            assert not authorize(guard, request_type, value)

        assert guard.calibration_active
        assert not authorize(guard, request_type, value)

    assert not guard.calibration_active
    assert authorize(guard, request_type, value)


@pytest.mark.parametrize("request_type", ["target", "power"])
def test_calibration_exception_cleanup(request_type):
    guard = make_guard()
    value = positive_request(request_type)

    with guard.heater_off_calibration():
        with pytest.raises(RuntimeError):
            with guard.heater_off_calibration():
                assert not authorize(guard, request_type, value)
                raise RuntimeError("Calibration aborted")

        assert guard.calibration_active
        assert not authorize(guard, request_type, value)

    assert not guard.calibration_active


@pytest.mark.parametrize("request_type", ["target", "power"])
def test_calibration_preserves_latched_fault(request_type):
    guard = make_guard()
    value = positive_request(request_type)

    guard.latch_sensor_fault("Existing thermal fault")

    with guard.heater_off_calibration():
        assert not authorize(guard, request_type, value)

    assert guard.fault_latched
    assert guard.fault_reason == "Existing thermal fault"
    assert not authorize(guard, request_type, value)


@pytest.mark.parametrize("request_type", ["target", "power"])
def test_concurrent_calibration_inhibition(request_type):
    guard = make_guard()
    value = positive_request(request_type)

    with ThreadPoolExecutor(max_workers=4) as executor:
        with guard.heater_off_calibration():
            futures = [
                executor.submit(authorize, guard, request_type, value)
                for _ in range(100)
            ]

            assert all(
                future.result(timeout=5.0) is False for future in futures
            )

    assert not guard.calibration_active


@pytest.mark.parametrize("request_type", ["target", "power"])
@pytest.mark.parametrize(
    "invalid_value",
    [None, False, True, "0", float("nan")],
)
def test_malformed_calibration_request_denied(
    request_type,
    invalid_value,
):
    guard = make_guard()

    with guard.heater_off_calibration():
        assert not authorize(guard, request_type, invalid_value)


@pytest.mark.parametrize("request_type", ["target", "power"])
@pytest.mark.parametrize("zero", [0, 0.0, -0.0])
def test_calibration_always_permits_numeric_zero(
    request_type,
    zero,
):
    guard = make_guard()
    guard.latch_sensor_fault("Existing thermal fault")

    with guard.heater_off_calibration():
        assert authorize(
            guard,
            request_type,
            zero,
            temperature=None,
            sample_time=None,
            current_time=None,
        )

    assert guard.fault_latched
    assert guard.fault_reason == "Existing thermal fault"


@pytest.mark.parametrize("request_type", ["target", "power"])
def test_calibration_preserves_sensor_fault_detection(
    request_type,
):
    guard = make_guard()
    value = positive_request(request_type)

    with guard.heater_off_calibration():
        assert not authorize(
            guard,
            request_type,
            value,
            temperature=float("nan"),
            heating_active=True,
        )

        assert guard.fault_latched

    assert guard.fault_latched
    assert guard.fault_reason == "Invalid sensor temperature"
    assert not authorize(guard, request_type, value)
