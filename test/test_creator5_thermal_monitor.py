"""Offline tests for Creator 5 sensor freshness monitoring."""

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from klippy.extras.creator5_thermal_guard import (
    ThermalGuard,
    ThermalSensorMonitor,
)


def make_monitor():
    guard = ThermalGuard(
        min_temp=0.0,
        max_temp=350.0,
        max_age=1.0,
    )
    return ThermalSensorMonitor(guard)


def test_missing_initial_reading_blocks_heating():
    monitor = make_monitor()

    assert not monitor.check(
        current_time=100.0,
        heating_active=False,
    )
    assert not monitor.fault_latched


def test_missing_initial_reading_during_heating_latches():
    monitor = make_monitor()

    assert not monitor.check(
        current_time=100.0,
        heating_active=True,
    )
    assert monitor.fault_latched


def test_fresh_reading_allows_heating():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.3,
        heating_active=False,
    )
    assert not monitor.fault_latched


def test_missing_updates_during_heating_latches():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    assert not monitor.check(
        current_time=101.1,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"


def test_stale_idle_reading_does_not_latch():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert not monitor.check(
        current_time=105.0,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_fresh_update_restores_idle_authorization():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert not monitor.check(
        current_time=105.0,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=105.0,
        received_time=105.1,
    )

    assert monitor.check(
        current_time=105.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_fresh_update_does_not_clear_latched_fault():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert not monitor.check(
        current_time=105.0,
        heating_active=True,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=106.0,
        received_time=106.1,
    )

    assert not monitor.check(
        current_time=106.3,
        heating_active=False,
    )

    assert monitor.fault_latched


def test_invalid_latest_reading_blocks_heating():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=-109.28,
        sample_time=100.3,
        received_time=100.4,
    )

    assert not monitor.check(
        current_time=100.6,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"


def test_out_of_order_sample_does_not_replace_latest():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=105.0,
        received_time=105.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=105.2,
    )

    assert monitor.check(
        current_time=105.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


@pytest.mark.parametrize(
    "sample_time",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_timestamp_blocks_authorization(sample_time):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=sample_time,
        received_time=100.2,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


@pytest.mark.parametrize(
    "sample_time",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_valid_timestamp_recovers_after_invalid_timestamp(sample_time):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=sample_time,
        received_time=100.0,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=101.0,
        received_time=101.1,
    )

    assert monitor.check(
        current_time=101.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_duplicate_timestamp_cannot_replace_invalid_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=-109.28,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.2,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    assert monitor.fault_latched


def test_duplicate_timestamp_does_not_refresh_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.9,
    )

    assert not monitor.check(
        current_time=101.1,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"


def test_future_timestamp_blocks_authorization():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=999999.0,
        received_time=100.2,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_future_timestamp_during_heating_latches():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=999999.0,
        received_time=100.0,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"


def test_valid_reading_recovers_after_future_timestamp():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=999999.0,
        received_time=100.2,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.6,
        received_time=100.7,
    )

    assert monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_future_timestamp_fault_remains_latched():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=999999.0,
        received_time=100.0,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.6,
        received_time=100.7,
    )

    assert not monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"


def test_valid_timestamp_at_receipt():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.3,
        heating_active=False,
    )


def test_future_timestamp_at_receipt_blocks_heating():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=101.0,
        received_time=100.0,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )


def test_future_timestamp_cannot_become_valid_with_time():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=101.0,
        received_time=100.0,
    )

    assert not monitor.check(
        current_time=101.3,
        heating_active=False,
    )


def test_future_timestamp_does_not_corrupt_history():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=999999.0,
        received_time=100.3,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.6,
        received_time=100.7,
    )

    assert monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert not monitor.fault_latched


@pytest.mark.parametrize(
    "received_time",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_receipt_timestamp_blocks_heating(
    received_time,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=received_time,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )


def test_invalid_receipt_preserves_timestamp_history():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=999999.0,
        received_time=float("nan"),
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=99.9,
        received_time=100.3,
    )

    assert not monitor.check(
        current_time=100.4,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.6,
        received_time=100.7,
    )

    assert monitor.check(
        current_time=100.9,
        heating_active=False,
    )


def test_receipt_timestamp_is_required():
    monitor = make_monitor()

    with pytest.raises(TypeError):
        monitor.record_sample(
            temperature=25.0,
            sample_time=100.0,
        )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )


def test_none_receipt_timestamp_invalidates_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.3,
        received_time=None,
    )

    assert not monitor.check(
        current_time=100.4,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_clock_rollback_cannot_restore_stale_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert not monitor.check(
        current_time=101.3,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_clock_rollback_during_heating_latches():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.8,
        heating_active=True,
    )

    assert not monitor.check(
        current_time=100.4,
        heating_active=True,
    )

    assert monitor.fault_latched


def test_receipt_clock_rollback_blocks_authorization():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.2,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.1,
        received_time=100.15,
    )

    assert not monitor.check(
        current_time=100.4,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_check_before_receipt_blocks_authorization():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.3,
    )

    assert not monitor.check(
        current_time=100.2,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_receipt_before_latest_check_blocks_authorization():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.6,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.2,
        received_time=100.3,
    )

    assert not monitor.check(
        current_time=100.7,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_equal_reference_timestamps_are_permitted():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.1,
        heating_active=False,
    )

    assert monitor.check(
        current_time=100.1,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_clock_catchup_does_not_restore_invalidated_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.6,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.7,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_fresh_sample_restores_idle_clock_recovery():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.6,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.7,
        received_time=100.8,
    )

    assert monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_clock_recovery_does_not_clear_latched_fault():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.6,
        heating_active=True,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    assert monitor.fault_latched
    original_reason = monitor.fault_reason

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.7,
        received_time=100.8,
    )

    assert not monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == original_reason


def test_repeated_rollback_preserves_reference_history():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.8,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.2,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.3,
        received_time=100.4,
    )

    assert not monitor.check(
        current_time=100.5,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.9,
        received_time=101.0,
    )

    assert monitor.check(
        current_time=101.1,
        heating_active=False,
    )


@pytest.mark.parametrize(
    "current_time",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_check_preserves_reference_history(
    current_time,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.6,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=current_time,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.3,
        received_time=100.4,
    )

    assert not monitor.check(
        current_time=100.5,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.7,
        received_time=100.8,
    )

    assert monitor.check(
        current_time=100.9,
        heating_active=False,
    )

    assert not monitor.fault_latched


def test_large_forward_clock_jump_invalidates_stale_reading():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.3,
        heating_active=True,
    )

    assert not monitor.check(
        current_time=999999.0,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"


@pytest.mark.parametrize(
    "field",
    ["sample_time", "received_time", "temperature"],
)
@pytest.mark.parametrize(
    "invalid_value",
    ["invalid", None, True, False, [], {}],
)
@pytest.mark.parametrize("heating_active", [False, True])
def test_malformed_sensor_input_blocks_heating(
    field,
    invalid_value,
    heating_active,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=heating_active,
    )

    sample = {
        "temperature": 221.0,
        "sample_time": 100.3,
        "received_time": 100.4,
    }
    sample[field] = invalid_value

    monitor.record_sample(**sample)

    assert not monitor.check(
        current_time=100.5,
        heating_active=heating_active,
    )

    assert monitor.fault_latched is heating_active


@pytest.mark.parametrize(
    "invalid_time",
    ["invalid", None, True, False, [], {}, 10**400],
)
@pytest.mark.parametrize("heating_active", [False, True])
def test_malformed_evaluation_time_blocks_heating(
    invalid_time,
    heating_active,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=heating_active,
    )

    assert not monitor.check(
        current_time=invalid_time,
        heating_active=heating_active,
    )

    assert monitor.fault_latched is heating_active

    # A valid clock alone must not restore the invalidated reading.
    assert not monitor.check(
        current_time=100.3,
        heating_active=heating_active,
    )


@pytest.mark.parametrize(
    "invalid_state",
    [None, 0, 1, 0.0, 1.0, "", "false", "true", [], {}],
)
def test_malformed_heating_state_latches_fault(invalid_state):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=False,
    )

    assert not monitor.check(
        current_time=100.3,
        heating_active=invalid_state,
    )

    assert monitor.fault_latched

    # A fresh reading must not clear the latched fault.
    monitor.record_sample(
        temperature=221.0,
        sample_time=100.4,
        received_time=100.5,
    )

    assert not monitor.check(
        current_time=100.6,
        heating_active=False,
    )


def test_concurrent_identical_sensor_updates():
    monitor = make_monitor()
    barrier = threading.Barrier(8, timeout=5.0)

    def record(_):
        barrier.wait()
        monitor.record_sample(
            temperature=220.0,
            sample_time=100.0,
            received_time=100.1,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(record, range(8)))

    assert monitor.check(
        current_time=100.2,
        heating_active=True,
    )

    assert not monitor.fault_latched


def test_concurrent_sensor_updates_preserve_latest_sample():
    monitor = make_monitor()
    barrier = threading.Barrier(8, timeout=5.0)

    def record(index):
        barrier.wait()
        monitor.record_sample(
            temperature=220.0,
            sample_time=100.0 + index * 0.1,
            received_time=100.8,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(record, range(8)))

    # Only the newest sample should still be fresh.
    assert monitor.check(
        current_time=101.65,
        heating_active=True,
    )

    assert not monitor.fault_latched


def test_concurrent_conflicting_duplicates_block_heating():
    monitor = make_monitor()
    barrier = threading.Barrier(8, timeout=5.0)

    def record(index):
        barrier.wait()
        monitor.record_sample(
            temperature=220.0 + index,
            sample_time=100.0,
            received_time=100.1,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(record, range(8)))

    assert not monitor.check(
        current_time=100.2,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"


def test_concurrent_healthy_updates_and_evaluations():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    barrier = threading.Barrier(8, timeout=5.0)

    def worker(index):
        barrier.wait()

        if index % 2 == 0:
            monitor.record_sample(
                temperature=221.0,
                sample_time=100.2,
                received_time=100.3,
            )
            return None

        return monitor.check(
            current_time=100.3,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(worker, range(8)))

    assert results[1::2] == [True] * 4
    assert not monitor.fault_latched


def test_concurrent_invalid_update_and_evaluations():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    barrier = threading.Barrier(8, timeout=5.0)

    def worker(index):
        barrier.wait()

        if index == 0:
            monitor.record_sample(
                temperature=float("nan"),
                sample_time=100.2,
                received_time=100.3,
            )
            return None

        return monitor.check(
            current_time=100.3,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(worker, range(8)))

    assert not monitor.check(
        current_time=100.4,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.5,
        received_time=100.6,
    )

    assert not monitor.check(
        current_time=100.7,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"


def test_concurrent_evaluations_latch_sensor_fault():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=float("nan"),
        sample_time=100.0,
        received_time=100.1,
    )

    barrier = threading.Barrier(8, timeout=5.0)

    def evaluate(_):
        barrier.wait()

        return monitor.check(
            current_time=100.2,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(evaluate, range(8)))

    assert results == [False] * 8
    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"


def test_concurrent_operations_preserve_original_fault():
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert not monitor.check(
        current_time=102.0,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"

    barrier = threading.Barrier(8, timeout=5.0)

    def worker(index):
        barrier.wait()

        if index == 0:
            monitor.record_sample(
                temperature=220.0,
                sample_time=102.1,
                received_time=102.2,
            )
            return None

        if index == 1:
            monitor.record_sample(
                temperature=float("nan"),
                sample_time=102.1,
                received_time=102.2,
            )
            return None

        return monitor.check(
            current_time=102.2,
            heating_active=True,
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(worker, range(8)))

    assert results[2:] == [False] * 6
    assert monitor.fault_latched
    assert monitor.fault_reason == "Stale sensor reading"

    monitor.record_sample(
        temperature=220.0,
        sample_time=102.3,
        received_time=102.4,
    )

    assert not monitor.check(
        current_time=102.5,
        heating_active=True,
    )

    assert monitor.fault_reason == "Stale sensor reading"


@pytest.mark.parametrize("initial_fault", [False, True])
def test_concurrent_monitor_lock_progress(initial_fault):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    if initial_fault:
        assert not monitor.check(
            current_time=102.0,
            heating_active=True,
        )
        assert monitor.fault_reason == "Stale sensor reading"

    monitor.record_sample(
        temperature=220.0,
        sample_time=102.1,
        received_time=102.2,
    )

    barrier = threading.Barrier(8, timeout=5.0)

    def worker(index):
        barrier.wait()

        for _ in range(100):
            if index % 4 == 0:
                monitor.record_sample(
                    temperature=220.0,
                    sample_time=102.1,
                    received_time=102.2,
                )

            elif index % 4 == 1:
                allowed = monitor.check(
                    current_time=102.2,
                    heating_active=True,
                )
                assert allowed is not initial_fault

            elif index % 4 == 2:
                assert monitor.fault_latched is initial_fault

            else:
                expected = "Stale sensor reading" if initial_fault else None
                assert monitor.fault_reason == expected

        return True

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(worker, range(8)))

    assert results == [True] * 8
    assert monitor.fault_latched is initial_fault

    assert (
        monitor.check(
            current_time=102.3,
            heating_active=True,
        )
        is not initial_fault
    )


@pytest.mark.parametrize(
    "invalid_temperature",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        -1.0,
        351.0,
        None,
        "invalid",
        True,
    ],
)
def test_transient_temperature_fault_during_heating(
    invalid_temperature,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=True,
    )

    monitor.record_sample(
        temperature=invalid_temperature,
        sample_time=100.3,
        received_time=100.4,
    )

    # A healthy reading arrives before the next evaluation.
    monitor.record_sample(
        temperature=221.0,
        sample_time=100.5,
        received_time=100.6,
    )

    assert not monitor.check(
        current_time=100.7,
        heating_active=True,
    )

    assert monitor.fault_latched
    assert monitor.fault_reason == "Invalid sensor temperature"


@pytest.mark.parametrize(
    "invalid_temperature",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        -1.0,
        351.0,
        None,
        "invalid",
        True,
    ],
)
def test_transient_temperature_fault_idle_recovery(
    invalid_temperature,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=25.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=False,
    )

    monitor.record_sample(
        temperature=invalid_temperature,
        sample_time=100.3,
        received_time=100.4,
    )

    monitor.record_sample(
        temperature=26.0,
        sample_time=100.5,
        received_time=100.6,
    )

    assert monitor.check(
        current_time=100.7,
        heating_active=False,
    )

    assert not monitor.fault_latched


@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("sample_time", float("nan")),
        ("sample_time", float("inf")),
        ("sample_time", None),
        ("sample_time", 105.0),
        ("received_time", float("nan")),
        ("received_time", float("inf")),
        ("received_time", None),
        ("received_time", 99.0),
    ],
)
@pytest.mark.parametrize("heating_active", [False, True])
def test_transient_timestamp_fault(
    field,
    invalid_value,
    heating_active,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=heating_active,
    )

    sample = {
        "temperature": 220.0,
        "sample_time": 100.3,
        "received_time": 100.4,
    }

    sample[field] = invalid_value
    monitor.record_sample(**sample)

    # A healthy reading arrives before evaluation.
    monitor.record_sample(
        temperature=221.0,
        sample_time=100.5,
        received_time=100.6,
    )

    allowed = monitor.check(
        current_time=100.7,
        heating_active=heating_active,
    )

    assert allowed is not heating_active
    assert monitor.fault_latched is heating_active

    if heating_active:
        assert monitor.fault_reason == "Stale sensor reading"


@pytest.mark.parametrize("heating_active", [False, True])
def test_transient_conflicting_duplicate_fault(heating_active):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=heating_active,
    )

    monitor.record_sample(
        temperature=225.0,
        sample_time=100.0,
        received_time=100.3,
    )

    monitor.record_sample(
        temperature=221.0,
        sample_time=100.4,
        received_time=100.5,
    )

    assert (
        monitor.check(
            current_time=100.6,
            heating_active=heating_active,
        )
        is not heating_active
    )

    assert monitor.fault_latched is heating_active

    if heating_active:
        assert monitor.fault_reason == "Invalid sensor temperature"


@pytest.mark.parametrize("heating_active", [False, True])
def test_transient_invalid_out_of_order_reading(heating_active):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    assert monitor.check(
        current_time=100.2,
        heating_active=heating_active,
    )

    monitor.record_sample(
        temperature=float("nan"),
        sample_time=99.9,
        received_time=100.3,
    )

    monitor.record_sample(
        temperature=221.0,
        sample_time=100.4,
        received_time=100.5,
    )

    assert (
        monitor.check(
            current_time=100.6,
            heating_active=heating_active,
        )
        is not heating_active
    )

    assert monitor.fault_latched is heating_active

    if heating_active:
        assert monitor.fault_reason == "Invalid sensor temperature"


@pytest.mark.parametrize(
    "previous_state, next_state",
    [
        (True, True),
        (True, False),
        (False, True),
        (False, False),
        (None, True),
    ],
)
def test_transient_fault_across_heating_state_transition(
    previous_state,
    next_state,
):
    monitor = make_monitor()

    monitor.record_sample(
        temperature=220.0,
        sample_time=100.0,
        received_time=100.1,
    )

    if previous_state is not None:
        assert monitor.check(
            current_time=100.2,
            heating_active=previous_state,
        )

    monitor.record_sample(
        temperature=float("nan"),
        sample_time=100.3,
        received_time=100.4,
    )

    monitor.record_sample(
        temperature=221.0,
        sample_time=100.5,
        received_time=100.6,
    )

    expected_fault = previous_state is True or next_state is True

    assert (
        monitor.check(
            current_time=100.7,
            heating_active=next_state,
        )
        is not expected_fault
    )

    assert monitor.fault_latched is expected_fault

    if expected_fault:
        assert monitor.fault_reason == "Invalid sensor temperature"
