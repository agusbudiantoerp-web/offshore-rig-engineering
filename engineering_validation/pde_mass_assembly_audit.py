"""Analytical reference for the PDE notebook's two-node inertia interpolation.

This module compares only the scalar shape-function coefficients. It does not
assert which mass formulation the inherited model intended.
"""
from __future__ import annotations

import numpy as np


def linear_shape_functions(xi: float) -> tuple[float, float]:
    if not np.isfinite(xi) or xi < -1.0 or xi > 1.0:
        raise ValueError("natural coordinate must be finite and within [-1, 1]")
    return 0.5 * (1.0 - xi), 0.5 * (1.0 + xi)


def two_node_consistent_mass(line_mass: float, element_length: float) -> np.ndarray:
    """Exact scalar consistent mass for a two-node linear element."""
    if not np.isfinite(line_mass) or line_mass <= 0:
        raise ValueError("line_mass must be finite and positive")
    if not np.isfinite(element_length) or element_length <= 0:
        raise ValueError("element_length must be finite and positive")
    return line_mass * element_length / 6.0 * np.array([[2.0, 1.0], [1.0, 2.0]])


def inherited_diagonal_cross_shape_mass(line_mass: float, element_length: float) -> np.ndarray:
    """Scalar diagonal-only coefficient implied by integrating N1*N2 per node."""
    if not np.isfinite(line_mass) or line_mass <= 0:
        raise ValueError("line_mass must be finite and positive")
    if not np.isfinite(element_length) or element_length <= 0:
        raise ValueError("element_length must be finite and positive")
    cross_integral = line_mass * element_length / 6.0
    return np.diag([cross_integral, cross_integral])


def mass_assembly_difference(line_mass: float, element_length: float) -> dict:
    consistent = two_node_consistent_mass(line_mass, element_length)
    inherited = inherited_diagonal_cross_shape_mass(line_mass, element_length)
    return {
        "consistent": consistent,
        "inherited_diagonal_only": inherited,
        "missing_inter_node_coupling": consistent - inherited,
        "inherited_to_consistent_diagonal_ratio": float(inherited[0, 0] / consistent[0, 0]),
    }
