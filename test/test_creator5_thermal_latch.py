"""Offline tests for Creator 5 thermal fault latching."""

from concurrent.futures import ThreadPoolExecutor

from klippy.extras.creator5_thermal_guard import ThermalFaultLatch


def test_initial_state_not_latched():
    latch = ThermalFaultLatch()

    assert not latch.latched
    assert latch.reason is None


def test_fault_becomes_latched():
    latch = ThermalFaultLatch()
    latch.trip("Thermistor disconnected")

    assert latch.latched
    assert latch.reason == "Thermistor disconnected"


def test_first_fault_reason_preserved():
    latch = ThermalFaultLatch()
    latch.trip("Thermistor disconnected")
    latch.trip("Sensor reading stale")

    assert latch.latched
    assert latch.reason == "Thermistor disconnected"


def test_fault_latch_persists():
    latch = ThermalFaultLatch()
    latch.trip("Invalid temperature")

    for _ in range(10):
        assert latch.latched


def test_repeated_fault_remains_latched():
    latch = ThermalFaultLatch()

    latch.trip("Sensor fault")
    latch.trip("Sensor fault")

    assert latch.latched
    assert latch.reason == "Sensor fault"


def test_separate_latches_are_independent():
    nozzle_latch = ThermalFaultLatch()
    bed_latch = ThermalFaultLatch()

    nozzle_latch.trip("Nozzle sensor fault")

    assert nozzle_latch.latched
    assert not bed_latch.latched
    assert bed_latch.reason is None


def test_missing_fault_reason_still_latches():
    latch = ThermalFaultLatch()
    latch.trip(None)

    assert latch.latched
    assert latch.reason == "Unknown thermal fault"


def test_empty_fault_reason_still_latches():
    latch = ThermalFaultLatch()
    latch.trip("")

    assert latch.latched
    assert latch.reason == "Unknown thermal fault"


def test_whitespace_fault_reason_still_latches():
    latch = ThermalFaultLatch()
    latch.trip("   ")

    assert latch.latched
    assert latch.reason == "Unknown thermal fault"


def test_invalid_fault_reason_still_latches():
    latch = ThermalFaultLatch()
    latch.trip(123)

    assert latch.latched
    assert latch.reason == "Unknown thermal fault"


def test_invalid_subsequent_reason_preserves_first_fault():
    latch = ThermalFaultLatch()

    latch.trip("Thermistor disconnected")
    latch.trip(None)

    assert latch.latched
    assert latch.reason == "Thermistor disconnected"


def test_concurrent_fault_reporting():
    latch = ThermalFaultLatch()
    reasons = [f"Thermal fault {i}" for i in range(32)]

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(latch.trip, reasons))

    assert latch.latched
    assert latch.reason in reasons


def test_concurrent_reports_preserve_existing_fault():
    latch = ThermalFaultLatch()
    latch.trip("Original thermal fault")

    reasons = [f"Additional fault {i}" for i in range(32)]

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(latch.trip, reasons))

    assert latch.latched
    assert latch.reason == "Original thermal fault"


def test_concurrent_invalid_fault_reasons():
    latch = ThermalFaultLatch()
    reasons = [None, "", "   ", 123] * 8

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(latch.trip, reasons))

    assert latch.latched
    assert latch.reason == "Unknown thermal fault"
