"""Isolated algebraic review of the inherited PDE-pipelay seabed penalty law.

This helper reproduces only the scalar penalty magnitude in sigma(). It does not
choose the physical contact sign, activate contact in a residual, or validate
the seabed coordinate/reference convention.
"""
import math


def seabed_penalty_magnitude(
    penetration_m: float,
    pipe_diameter_m: float,
    submerged_weight_n_per_m: float,
) -> float:
    """Return the inherited non-negative penalty magnitude [N/m].

    The equivalent dimensionless forms avoid unnecessary diameter-squared and
    penetration-squared intermediates. A finite-input case whose physical
    output cannot be represented as a finite float is rejected explicitly.
    """
    values = (penetration_m, pipe_diameter_m, submerged_weight_n_per_m)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Seabed penalty inputs must be finite.")
    if pipe_diameter_m <= 0.0:
        raise ValueError("Pipe diameter must be positive.")
    if submerged_weight_n_per_m < 0.0:
        raise ValueError("Submerged weight magnitude cannot be negative.")

    k = penetration_m
    if k < 0.0 or submerged_weight_n_per_m == 0.0:
        return 0.0

    # Algebraically equivalent to the inherited piecewise law, but avoids
    # forming k**2 and diameter**2, which can overflow for valid finite inputs.
    normalized_penetration = k / pipe_diameter_m
    if not math.isfinite(normalized_penetration):
        raise FloatingPointError("Seabed penalty normalized penetration overflowed.")

    if normalized_penetration <= 0.05:
        shape = 100.0 * normalized_penetration * normalized_penetration
    else:
        shape = 10.0 * (normalized_penetration - 0.025)

    result = submerged_weight_n_per_m * shape
    if not math.isfinite(result):
        raise FloatingPointError("Seabed penalty magnitude exceeds finite numeric range.")
    return result
