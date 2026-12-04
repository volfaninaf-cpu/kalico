"""Offline lifecycle tests for Creator 5 thermal protection."""

from klippy.extras.creator5_thermal_guard import (
    ThermalFaultLatch,
    sensor_allows_heating,
    sensor_reading_fresh,
    sensor_temperature_valid,
)


def evaluate_sensor(
    latch,
    temperature,
    sample_time,
    current_time,
    heating_active=False,
):
    """Simulate interaction between protection components."""

    # Illustrative limits for offline testing only.
    valid = sensor_temperature_valid(temperature, 0.0, 350.0)

    fresh = sensor_reading_fresh(
        sample_time=sample_time,
        current_time=current_time,
        max_age=1.0,
    )

    if heating_active:
        if not valid:
            latch.trip("Invalid sensor temperature")
        elif not fresh:
            latch.trip("Stale sensor reading")

    return sensor_allows_heating(
        temperature=temperature,
        sensor_valid=valid,
        sensor_fresh=fresh,
        fault_latched=latch.latched,
    )


def test_healthy_sensor_permits_heating():
    latch = ThermalFaultLatch()

    assert evaluate_sensor(latch, 25.0, 100.0, 100.3)
    assert not latch.latched


def test_disconnected_idle_nozzle_does_not_latch():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, -109.28, 100.0, 100.3)
    assert not latch.latched


def test_disconnect_during_heating_latches_fault():
    latch = ThermalFaultLatch()

    assert evaluate_sensor(latch, 220.0, 100.0, 100.3, True)

    assert not evaluate_sensor(latch, -109.28, 101.0, 101.3, True)

    assert latch.latched
    assert latch.reason == "Invalid sensor temperature"


def test_reconnection_does_not_restore_authorization():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, -109.28, 100.0, 100.3, True)

    assert not evaluate_sensor(latch, 25.0, 101.0, 101.3)

    assert latch.latched


def test_stale_reading_during_heating_latches_fault():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, 220.0, 100.0, 105.0, True)

    assert latch.latched
    assert latch.reason == "Stale sensor reading"


def test_idle_sensor_reconnection_permits_authorization():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, -109.28, 100.0, 100.3)

    assert evaluate_sensor(latch, 25.0, 101.0, 101.3)

    assert not latch.latched


def test_missing_reading_blocks_authorization():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, 25.0, None, 100.0)

    assert not latch.latched


def test_nonfinite_reading_during_heating_latches():
    latch = ThermalFaultLatch()

    assert not evaluate_sensor(latch, float("nan"), 100.0, 100.3, True)

    assert latch.latched
