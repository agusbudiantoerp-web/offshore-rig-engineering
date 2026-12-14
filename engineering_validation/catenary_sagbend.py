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

    The implementation uses 1-cos(theta)=2*sin(theta/2)**2 to avoid
    catastrophic cancellation for small angles. Results outside the finite
    floating-point range are rejected rather than returned as inf/nan.
    """
    try:
        w, dz, theta = map(float, (
            submerged_weight_per_length, vertical_rise, tangent_angle_rad
        ))
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Catenary inputs must be finite real numbers") from exc
    if not all(math.isfinite(value) for value in (w, dz, theta)):
        raise ValueError("All catenary inputs must be finite")
    if w <= 0.0:
        raise ValueError("submerged_weight_per_length must be positive")
    if dz <= 0.0:
        raise ValueError("vertical_rise must be positive")
    if not 0.0 < theta < math.pi / 2.0:
        raise ValueError("tangent_angle_rad must be between 0 and pi/2")

    cosine = math.cos(theta)
    half_sine = math.sin(theta / 2.0)
    one_minus_cosine = 2.0 * half_sine * half_sine
    if cosine <= 0.0 or one_minus_cosine <= 0.0:
        raise ValueError("Catenary angle is outside the numerically resolvable domain")

    # a = dz / (sec(theta)-1) = dz*cos(theta)/(1-cos(theta)).
    parameter = dz * cosine / one_minus_cosine
    horizontal_tension = w * parameter
    layoff_tension = horizontal_tension / cosine

    # asinh(tan(theta)) = log((1+sin(theta))/cos(theta)).
    # This avoids an intermediate tan(theta) overflow near pi/2.
    horizontal_offset = parameter * math.log1p(math.sin(theta)) - parameter * math.log(cosine)
    arc_length = parameter * (math.sin(theta) / cosine)

    result = {
        "horizontal_tension": horizontal_tension,
        "layoff_tension": layoff_tension,
        "touchdown_radius": parameter,
        "horizontal_offset": horizontal_offset,
        "arc_length": arc_length,
    }
    if not all(math.isfinite(value) for value in result.values()):
        raise ValueError("Catenary result exceeds the finite floating-point range")
    return result
