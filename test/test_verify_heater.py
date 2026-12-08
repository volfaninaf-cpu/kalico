"""Offline regression tests for heater verification."""

from unittest.mock import Mock

import pytest

from klippy.extras.verify_heater import HeaterCheck


def make_heater_check(
    temperature=25.0,
    target=200.0,
    heater_name="extruder",
):
    reactor = Mock()
    reactor.NEVER = float("inf")
    reactor.NOW = 0.0

    printer = Mock()
    printer.get_reactor.return_value = reactor

    config = Mock()
    config.get_printer.return_value = printer
    config.get_name.return_value = f"verify_heater {heater_name}"
    config.getfloat.side_effect = lambda name, default, **kwargs: default

    verifier = HeaterCheck(config)
    verifier.heater = Mock()
    verifier.heater.get_temp.return_value = (
        temperature,
        target,
    )

    return verifier, printer


def test_verify_heater_off_does_not_shutdown():
    verifier, printer = make_heater_check(
        temperature=25.0,
        target=0.0,
    )

    for eventtime in range(120):
        assert verifier.check_event(float(eventtime)) == eventtime + 1.0

    printer.invoke_shutdown.assert_not_called()


def test_verify_heater_healthy_temperature():
    verifier, printer = make_heater_check(
        temperature=200.0,
        target=200.0,
    )

    for eventtime in range(120):
        verifier.check_event(float(eventtime))

    assert verifier.error == 0.0
    printer.invoke_shutdown.assert_not_called()


def test_verify_heater_normal_temperature_gain():
    verifier, printer = make_heater_check()

    for eventtime in range(35):
        temperature = min(25.0 + eventtime * 5.0, 200.0)

        verifier.heater.get_temp.return_value = (
            temperature,
            200.0,
        )

        verifier.check_event(float(eventtime))

    printer.invoke_shutdown.assert_not_called()


def test_verify_heater_failure_to_heat():
    verifier, printer = make_heater_check()

    for eventtime in range(25):
        result = verifier.check_event(float(eventtime))

        if result == float("inf"):
            break

    assert result == float("inf")
    printer.invoke_shutdown.assert_called_once()


def test_verify_heater_failure_to_maintain_target():
    verifier, printer = make_heater_check(
        temperature=200.0,
        target=200.0,
    )

    verifier.check_event(0.0)

    verifier.heater.get_temp.return_value = (
        150.0,
        200.0,
    )

    for eventtime in range(1, 10):
        result = verifier.check_event(float(eventtime))

        if result == float("inf"):
            break

    assert result == float("inf")
    printer.invoke_shutdown.assert_called_once()


@pytest.mark.parametrize(
    "heater_name, expected_gain_time",
    [
        ("extruder", 20.0),
        ("heater_bed", 60.0),
    ],
)
def test_verify_heater_default_gain_time(
    heater_name,
    expected_gain_time,
):
    verifier, _ = make_heater_check(
        heater_name=heater_name,
    )

    assert verifier.check_gain_time == expected_gain_time


def test_verify_heater_delayed_gain_deadline():
    verifier, printer = make_heater_check()

    verifier.check_event(0.0)

    assert verifier.approaching_target

    verifier.check_event(25.0)

    assert not verifier.approaching_target

    result = verifier.check_event(26.0)

    assert result == float("inf")
    printer.invoke_shutdown.assert_called_once()
