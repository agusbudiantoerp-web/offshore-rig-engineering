"""Non-invasive consistency check for supplied versus dispersion-derived wave inputs.

The check reports rounding differences; it never overwrites model inputs.
"""
from __future__ import annotations

import math

from .wave_dispersion import solve_wave_number


def check_linear_wave_input_consistency(
    period_s: float,
    depth_m: float,
    gravity_m_s2: float,
    supplied_wave_number_rad_m: float,
    supplied_angular_frequency_rad_s: float,
    *,
    relative_tolerance: float = 0.005,
) -> dict[str, float | bool | str]:
    values = (
        period_s, depth_m, gravity_m_s2, supplied_wave_number_rad_m,
        supplied_angular_frequency_rad_s, relative_tolerance,
    )
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Wave consistency inputs must all be finite.")
    if min(period_s, depth_m, gravity_m_s2, supplied_wave_number_rad_m,
           supplied_angular_frequency_rad_s) <= 0:
        raise ValueError("Period, depth, gravity, wave number and frequency must be positive.")
    if relative_tolerance < 0:
        raise ValueError("Relative tolerance cannot be negative.")

    derived_omega = 2.0 * math.pi / period_s
    derived_k = solve_wave_number(period_s, depth_m, gravity_m_s2)
    k_error = abs(supplied_wave_number_rad_m - derived_k) / derived_k
    omega_error = abs(supplied_angular_frequency_rad_s - derived_omega) / derived_omega
    consistent = k_error <= relative_tolerance and omega_error <= relative_tolerance

    return {
        "derived_wave_number_rad_m": derived_k,
        "derived_angular_frequency_rad_s": derived_omega,
        "supplied_wave_number_relative_error": k_error,
        "supplied_angular_frequency_relative_error": omega_error,
        "relative_tolerance": relative_tolerance,
        "within_rounding_tolerance": consistent,
        "status": "WITHIN_ROUNDING_TOLERANCE" if consistent else "REVIEW_REQUIRED",
    }
