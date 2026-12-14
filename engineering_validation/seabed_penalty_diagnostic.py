"""Isolated algebraic diagnostic for the inherited PDE pipelay seabed penalty law.

This helper is not wired into the notebook residual and does not decide whether
or where contact forces belong in the governing weak form.
"""
from __future__ import annotations

import math


def seabed_penalty_magnitude(penetration: float, pipe_diameter: float, force_scale: float) -> float:
    """Return the nonnegative penalty magnitude k0 from the reviewed sigma law.

    penetration is k = -phi(x,y,z)·e3 + d0/2 in the notebook.
    force_scale is ||fe_g||. The inherited vector reaction is -k0*e3.
    """
    values = (penetration, pipe_diameter, force_scale)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("penetration, pipe_diameter and force_scale must be finite")
    k = float(penetration)
    d0 = float(pipe_diameter)
    scale = float(force_scale)
    if d0 <= 0.0:
        raise ValueError("pipe_diameter must be positive")
    if scale < 0.0:
        raise ValueError("force_scale must be nonnegative")
    if k < 0.0 or scale == 0.0:
        return 0.0

    transition = d0 / 20.0
    linear_offset = d0 / 40.0
    ramp_width = d0 / 8.0 - d0 / 40.0
    if k <= transition:
        return (scale * 10.0 * k * k) / (ramp_width * d0)
    return scale * (k - linear_offset) / ramp_width


def seabed_penalty_potential(penetration: float, pipe_diameter: float, force_scale: float) -> float:
    """Return the conservative contact potential integral from zero penetration.

    This reproduces the source model's U(k)=integral_0^k k_s(x) dx. It is an
    energy diagnostic only and is not added to the inherited solver.
    """
    values = (penetration, pipe_diameter, force_scale)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("penetration, pipe_diameter and force_scale must be finite")
    k = float(penetration)
    d0 = float(pipe_diameter)
    scale = float(force_scale)
    if d0 <= 0.0:
        raise ValueError("pipe_diameter must be positive")
    if scale < 0.0:
        raise ValueError("force_scale must be nonnegative")
    if k <= 0.0 or scale == 0.0:
        return 0.0

    transition = d0 / 20.0
    linear_offset = d0 / 40.0
    ramp_width = d0 / 8.0 - d0 / 40.0
    coefficient = scale * 10.0 / (ramp_width * d0)
    transition_potential = coefficient * transition**3 / 3.0
    if k <= transition:
        return coefficient * k**3 / 3.0
    linear_increment = scale / ramp_width * (
        0.5 * (k**2 - transition**2) - linear_offset * (k - transition)
    )
    return transition_potential + linear_increment
