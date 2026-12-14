"""Independent catenary identities for the static pipelay touchdown/sagbend state.

This is a bounded analytical diagnostic, not a replacement for the legacy solver.
Angles are measured from the horizontal tangent at the seabed touchdown point.
"""
from __future__ import annotations

import math


def catenary_sagbend_state(
    submerged_weight_per_length: float,
    vertical_rise: float,
    tangent_angle_rad: float,
) -> dict[str, float]:
    """Return H, T, touchdown radius, horizontal offset and arc length.

    For a uniform vertical line load w, the catenary parameter is a=H/w.
    At tangent angle theta, y=a(sec(theta)-1), T=H sec(theta).
    """
    values = (submerged_weight_per_length, vertical_rise, tangent_angle_rad)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("All catenary inputs must be finite")
    w, dz, theta = map(float, values)
    if w <= 0.0:
        raise ValueError("submerged_weight_per_length must be positive")
    if dz <= 0.0:
        raise ValueError("vertical_rise must be positive")
    if not 0.0 < theta < math.pi / 2.0:
        raise ValueError("tangent_angle_rad must be between 0 and pi/2")

    cosine = math.cos(theta)
    secant = 1.0 / cosine
    parameter = dz / (secant - 1.0)
    horizontal_tension = w * parameter
    tension_at_layoff = horizontal_tension / cosine
    horizontal_offset = parameter * math.asinh(math.tan(theta))
    arc_length = parameter * math.tan(theta)
    return {
        "horizontal_tension": horizontal_tension,
        "layoff_tension": tension_at_layoff,
        "touchdown_radius": parameter,
        "horizontal_offset": horizontal_offset,
        "arc_length": arc_length,
    }
