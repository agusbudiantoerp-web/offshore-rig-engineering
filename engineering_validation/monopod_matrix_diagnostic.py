"""Non-invasive diagnostics for the inherited monopod 2-DOF stiffness matrix.

This module reports algebraic symmetry mismatch only. It does not assert that
the physical model must be symmetric or alter any engineering coefficient.
"""
from __future__ import annotations

import math


def relative_off_diagonal_mismatch(k12: float, k21: float) -> float:
    """Return |k12-k21| / max(|k12|, |k21|), with strict finite checks."""
    values = (float(k12), float(k21))
    if not all(math.isfinite(value) for value in values):
        raise ValueError("off-diagonal stiffness terms must be finite")
    scale = max(abs(values[0]), abs(values[1]))
    if scale == 0.0:
        return 0.0
    return abs(values[0] - values[1]) / scale
