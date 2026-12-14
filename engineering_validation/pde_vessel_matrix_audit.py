"""Source-independent diagnostics for vessel Coriolis/gyroscopic matrices.

These checks assess algebraic structure only; they do not construct or repair
a physical marine-craft Coriolis model.
"""
from __future__ import annotations

import numpy as np


def coriolis_structure_diagnostic(matrix, velocity, *, rtol: float = 1e-10) -> dict:
    """Report skew-symmetry defect and instantaneous quadratic power.

    For a standard energy-preserving Coriolis/gyroscopic term, C is
    skew-symmetric and v.T @ C @ v is zero (up to numerical tolerance).
    """
    c = np.asarray(matrix, dtype=float)
    v = np.asarray(velocity, dtype=float)
    if c.ndim != 2 or c.shape[0] != c.shape[1]:
        raise ValueError("Coriolis matrix must be square")
    if v.ndim != 1 or v.size != c.shape[0]:
        raise ValueError("velocity must be a vector matching the matrix")
    if not np.isfinite(c).all() or not np.isfinite(v).all():
        raise ValueError("matrix and velocity must be finite")
    scale = max(float(np.linalg.norm(c, ord="fro")), 1.0)
    defect = float(np.linalg.norm(c + c.T, ord="fro") / scale)
    power = float(v @ c @ v)
    power_scale = max(float(np.linalg.norm(v) ** 2 * np.linalg.norm(c, ord=2)), 1.0)
    return {
        "skew_symmetry_relative_defect": defect,
        "quadratic_power": power,
        "quadratic_power_relative": abs(power) / power_scale,
        "skew_symmetric_within_tolerance": defect <= rtol,
        "power_neutral_within_tolerance": abs(power) / power_scale <= rtol,
    }
