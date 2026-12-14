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
    """Return the inherited non-negative penalty magnitude [N/m]."""
    values = (penetration_m, pipe_diameter_m, submerged_weight_n_per_m)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Seabed penalty inputs must be finite.")
    if pipe_diameter_m <= 0.0:
        raise ValueError("Pipe diameter must be positive.")
    if submerged_weight_n_per_m < 0.0:
        raise ValueError("Submerged weight magnitude cannot be negative.")

    k = penetration_m
    if k < 0.0:
        return 0.0

    transition = pipe_diameter_m / 20.0
    if k <= transition:
        denominator = (
            (pipe_diameter_m / 8.0 - pipe_diameter_m / 40.0)
            * pipe_diameter_m
        )
        return (
            submerged_weight_n_per_m * 10.0 * k**2 / denominator
        )

    return (
        submerged_weight_n_per_m
        * (k - pipe_diameter_m / 40.0)
        / (pipe_diameter_m / 8.0 - pipe_diameter_m / 40.0)
    )
