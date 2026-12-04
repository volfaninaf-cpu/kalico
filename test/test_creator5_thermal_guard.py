"""Offline characterization tests for Creator 5 thermal protection."""

import math

import pytest

from klippy.extras.thermistor import Thermistor

ADC_MAX = 4095
SAMPLE_COUNT = 8
MAX_ADC = ADC_MAX * SAMPLE_COUNT


@pytest.fixture
def thermistor():
    sensor = Thermistor(4700.0, 0.0)
    sensor.setup_coefficients(
        25.0,
        100000.0,
        150.0,
        1770.0,
        250.0,
        230.0,
        name="Generic 3950",
    )
    return sensor


def adc_limits(sensor, min_temp, max_temp):
    low, high = sorted(
        [
            sensor.calc_adc(min_temp),
            sensor.calc_adc(max_temp),
        ]
    )
    return (
        max(0, min(0xFFFF, int(low * MAX_ADC))),
        max(0, min(0xFFFF, math.ceil(high * MAX_ADC))),
    )


@pytest.mark.parametrize(
    "heater,min_temp,max_temp",
    [
        ("extruder", -200, 350),
        ("extruder1", -200, 350),
        ("extruder2", -200, 350),
        ("extruder3", -200, 350),
        ("heater_bed", -100, 130),
        ("chamber_heater", -100, 80),
    ],
)
def test_current_open_circuit_range(thermistor, heater, min_temp, max_temp):
    """Document the existing ADC range limitation."""
    low, high = adc_limits(thermistor, min_temp, max_temp)
    assert low <= MAX_ADC <= high, heater


@pytest.mark.parametrize(
    "min_temp,max_temp",
    [
        (-200, 350),
        (-100, 130),
        (-100, 80),
    ],
)
def test_short_circuit_rejected(thermistor, min_temp, max_temp):
    low, high = adc_limits(thermistor, min_temp, max_temp)
    assert not low <= 0 <= high


def test_open_circuit_temperature(thermistor):
    assert thermistor.calc_temp(1.0) == pytest.approx(-109.28, abs=0.1)


def test_normal_room_temperature(thermistor):
    adc = thermistor.calc_adc(25.0)
    assert thermistor.calc_temp(adc) == pytest.approx(25.0, abs=0.1)
