"""Experimental Creator 5 thermal protection policy.

This module is intended for offline development and testing.
It is not yet integrated with the printer heater controller.
"""

import math


def sensor_allows_heating(
    *,
    temperature: float,
    sensor_valid: bool,
    sensor_fresh: bool,
    fault_latched: bool,
) -> bool:
    """Determine whether sensor conditions permit heating."""

    if fault_latched:
        return False

    if not sensor_valid:
        return False

    if not sensor_fresh:
        return False

    if not math.isfinite(temperature):
        return False

    return True
