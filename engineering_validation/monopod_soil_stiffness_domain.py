"""Domain checks for the inherited linear frequency-dependent monopod soil fits.

This module only checks the mathematical positivity domain of the two supplied
linear fits. It does not validate their physical calibration or solve the
frequency-dependent eigenproblem.
"""
from __future__ import annotations

import math

K1_SLOPE_PER_RAD_S = 0.0318
KTHETA_SLOPE_PER_RAD_S = 0.137


def soil_stiffness_factors(omega_rad_s: float) -> tuple[float, float]:
    """Return dimensionless factors multiplying k1 and k_theta.

    The inherited fits are k1 = 2.16e9*(1 - 0.0318*omega) and
    k_theta = 3.63e12*(1 - 0.137*omega).
    """
    omega = float(omega_rad_s)
    if not math.isfinite(omega) or omega < 0.0:
        raise ValueError("omega_rad_s must be finite and non-negative.")
    return (
        1.0 - K1_SLOPE_PER_RAD_S * omega,
        1.0 - KTHETA_SLOPE_PER_RAD_S * omega,
    )


def validate_soil_stiffness_frequency(omega_rad_s: float) -> tuple[float, float]:
    """Reject frequencies where either inherited stiffness factor is non-positive."""
    factors = soil_stiffness_factors(omega_rad_s)
    if any(factor <= 0.0 for factor in factors):
        raise ValueError(
            "Frequency is outside the positive-stiffness domain of the inherited "
            "linear soil fits; do not extrapolate this model."
        )
    return factors


def positive_fit_frequency_limit_rad_s() -> float:
    """Strict upper limit where both inherited stiffness factors remain positive."""
    return min(1.0 / K1_SLOPE_PER_RAD_S, 1.0 / KTHETA_SLOPE_PER_RAD_S)
