"""Independent plane-stress von Mises interaction diagnostic.

This helper verifies the stress-invariant algebra used in the static pipelay
post-processing. It does not establish whether the input stress components,
pressure model, material allowables or omitted shear stresses are appropriate.
"""
from __future__ import annotations

import math


def plane_stress_von_mises(axial: float, hoop: float, shear: float = 0.0) -> float:
    values = (axial, hoop, shear)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Stress components must be finite")
    sx, sh, tau = map(float, values)
    equivalent_squared = sx * sx + sh * sh - sx * sh + 3.0 * tau * tau
    return math.sqrt(max(0.0, equivalent_squared))


def max_bending_surface_von_mises(
    axial_membrane: float,
    bending: float,
    hoop: float,
    shear: float = 0.0,
) -> float:
    values = (axial_membrane, bending, hoop, shear)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Stress components must be finite")
    return max(
        plane_stress_von_mises(float(axial_membrane) + float(bending), hoop, shear),
        plane_stress_von_mises(float(axial_membrane) - float(bending), hoop, shear),
    )
