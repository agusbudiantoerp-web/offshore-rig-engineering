"""Independent plane-stress von Mises interaction diagnostic.

This helper verifies the stress-invariant algebra used in the static pipelay
post-processing. It does not establish whether the input stress components,
pressure model, material allowables or omitted shear stresses are appropriate.
"""
from __future__ import annotations

import math
import sys


def _equivalent_stress(axial: float, hoop: float, shear: float) -> float:
    values = (axial, hoop, shear)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Stress components must be finite")
    sx, sh, tau = map(float, values)
    scale = max(abs(sx), abs(sh), abs(tau))
    if scale == 0.0:
        return 0.0

    # Scale before squaring so large but finite stresses do not silently
    # overflow intermediate squares and return an infinite equivalent stress.
    sx_n, sh_n, tau_n = sx / scale, sh / scale, tau / scale
    invariant = sx_n * sx_n + sh_n * sh_n - sx_n * sh_n + 3.0 * tau_n * tau_n
    multiplier = math.sqrt(max(0.0, invariant))
    # Check the multiplication boundary before evaluating it. This makes the
    # overflow contract explicit and avoids relying on platform float behavior.
    if multiplier > 1.0 and scale > sys.float_info.max / multiplier:
        raise ValueError("Equivalent stress is outside the finite numeric range")
    result = scale * multiplier
    if not math.isfinite(result):
        raise ValueError("Equivalent stress is outside the finite numeric range")
    return result


def plane_stress_von_mises(axial: float, hoop: float, shear: float = 0.0) -> float:
    """Return plane-stress von Mises equivalent stress, rejecting overflow."""
    return _equivalent_stress(axial, hoop, shear)


def max_bending_surface_von_mises(
    axial_membrane: float,
    bending: float,
    hoop: float,
    shear: float = 0.0,
) -> float:
    values = (axial_membrane, bending, hoop, shear)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Stress components must be finite")
    axial, bend, hoop_stress, shear_stress = map(float, values)
    # Guard same-sign addition before forming the surface stress. The
    # opposite-sign subtraction cannot overflow when both operands are finite.
    max_float = sys.float_info.max
    if axial != 0.0 and bend != 0.0 and (axial > 0.0) == (bend > 0.0):
        if abs(axial) > max_float - abs(bend):
            raise ValueError("Combined axial surface stress is outside the finite numeric range")
    tensile_face = axial + bend
    compressive_face = axial - bend
    if not math.isfinite(tensile_face) or not math.isfinite(compressive_face):
        raise ValueError("Combined axial surface stress is outside the finite numeric range")
    return max(
        _equivalent_stress(tensile_face, hoop_stress, shear_stress),
        _equivalent_stress(compressive_face, hoop_stress, shear_stress),
    )
