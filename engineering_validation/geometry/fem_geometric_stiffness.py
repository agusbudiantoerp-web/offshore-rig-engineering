"""Preliminary 2D beam-column geometric stiffness kernel.

The returned matrix uses local bending DOFs [v_i, rz_i, v_j, rz_j].
Axial force is signed: tension is positive and compression is negative.
The tangent contribution is K_t = K_elastic + K_geometric.

This is an element kernel only. It is NOT a complete second-order solver:
no equilibrium iteration, load stepping, imperfection, residual stress,
member stability check, or 3D frame assembly is provided here.
"""
from __future__ import annotations

import math
import numpy as np


def beam_column_geometric_stiffness_2d(
    length_m: float,
    axial_force_N: float,
) -> np.ndarray:
    """Return the 4x4 cubic-Hermite beam-column geometric stiffness matrix.

    Positive axial force (tension) is stabilizing; negative axial force
    (compression) contributes negative geometric stiffness.
    """
    try:
        length = float(length_m)
        axial = float(axial_force_N)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Length and axial force must be finite numeric values.") from exc
    if not math.isfinite(length) or length <= 0.0:
        raise ValueError("length_m must be finite and positive.")
    if not math.isfinite(axial):
        raise ValueError("axial_force_N must be finite.")
    coefficient = axial / (30.0 * length)
    matrix = coefficient * np.array([
        [36.0, 3.0*length, -36.0, 3.0*length],
        [3.0*length, 4.0*length**2, -3.0*length, -length**2],
        [-36.0, -3.0*length, 36.0, -3.0*length],
        [3.0*length, -length**2, -3.0*length, 4.0*length**2],
    ], dtype=float)
    return matrix
