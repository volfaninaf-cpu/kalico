
# Creator 5 Thermal Safety Research

## Development baseline

- Firmware: OpenCreator / Kalico
- Baseline commit: 688e2e5c
- Research branch: research/creator5-thermal-safety
- Characterization commit: 628192ff
- Existing regression tests: 159 passed
- Thermal characterization tests: 11 passed
- Hardware validation: Not performed

## TH-001: Conditional thermistor protection

### Observed behavior

Offline simulation using the configured Generic 3950
thermistor model demonstrates that the calculated ADC
limits accept an ideal open-circuit reading for all
four nozzle heaters, the bed heater, and chamber heater.

The simulated open-circuit temperature is approximately
-109.28 degrees Celsius.

These results do not establish actual hardware fault
behavior or prove that thermal runaway will occur.

### Protection requirements

- TH-001-R01: Permit heating with a valid, fresh sensor.
- TH-001-R02: Permit disconnected inactive nozzles
  without unnecessarily shutting down the printer.
- TH-001-R03: Reject heating requests when the
  associated temperature sensor is disconnected.
- TH-001-R04: Initiate a safety shutdown if a sensor
  becomes invalid during active heating.
- TH-001-R05: Reject heating with missing or stale
  temperature readings.
- TH-001-R06: Reject non-finite temperature readings.
- TH-001-R07: Always permit heater-off requests.
- TH-001-R08: Prevent automatic heating restart
  following a latched thermal fault.
- TH-001-R09: Cover alternate heater activation paths,
  including PID and MPC calibration.
- TH-001-R10: Preserve existing MCU safety mechanisms.
- TH-001-R11: Avoid deadlocks during fault handling.
- TH-001-R12: Preserve supported tool changes and
  valid docked-tool preheating.

### Relevant implementation locations

- klippy/extras/heaters.py
- klippy/extras/verify_heater.py
- klippy/extras/adc_temperature.py
- klippy/extras/thermistor.py
- klippy/extras/pid_calibrate.py
- klippy/extras/control_mpc.py
- klippy/printer.py

### Validation requirements

- Offline unit testing
- Heater controller integration testing
- Calibration regression testing
- Toolchanger regression testing
- Independent code review
- Controlled hardware validation

### Restrictions

Do not deploy experimental thermal protection code
to an operational printer before appropriate review
and controlled validation.

Software protection does not replace independent
hardware thermal protection.
