"""Boundary-condition utilities for reviewed PDE notebook copies."""
from __future__ import annotations

import numpy as np


def enforce_fixed_node_derivative(
    rhs: np.ndarray,
    node_count: int,
    node_index: int = 0,
) -> np.ndarray:
    """Zero all six coordinate and six velocity derivatives at a fixed node.

    The reviewed PDE notebook stores twelve field blocks of length node_count:
    x, xdot, y, ydot, z, zdot, phi, phidot, theta, thetadot, psi, psidot.
    The ODE right-hand side has the corresponding derivative ordering.
    """
    if isinstance(node_count, bool) or not isinstance(node_count, (int, np.integer)) or node_count <= 0:
        raise ValueError("node_count must be a positive integer")
    if isinstance(node_index, bool) or not isinstance(node_index, (int, np.integer)):
        raise ValueError("node_index must be an integer")
    if not 0 <= node_index < node_count:
        raise ValueError("node_index must be within the mesh")
    values = np.asarray(rhs, dtype=float)
    if values.shape != (12 * node_count,):
        raise ValueError("rhs must contain twelve node-sized state derivative blocks")
    if not np.isfinite(values).all():
        raise ValueError("rhs must contain only finite values")
    constrained = values.copy()
    constrained[node_index::node_count] = 0.0
    return constrained
