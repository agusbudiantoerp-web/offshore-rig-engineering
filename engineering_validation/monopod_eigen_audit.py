"""Independent scalar audit of the inherited 2-DOF monopod eigenproblem.

The helper evaluates det(K - lambda M)=0 for a 2x2 matrix and diagonal
positive mass matrix. It is an algebraic cross-check only; it does not validate
the physical coordinates, soil impedance, or the suitability of a
non-symmetric stiffness matrix for modal interpretation.
"""
from __future__ import annotations

import math


def generalized_eigenvalues_2dof(
    k11: float, k12: float, k21: float, k22: float,
    m11: float, m22: float,
) -> tuple[float, float]:
    values = tuple(float(v) for v in (k11, k12, k21, k22, m11, m22))
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Matrix and mass terms must be finite.")
    k11, k12, k21, k22, m11, m22 = values
    if m11 <= 0.0 or m22 <= 0.0:
        raise ValueError("Diagonal generalized masses must be positive.")

    # det(K - lambda M) = a*lambda**2 + b*lambda + c
    a = m11 * m22
    b = -(k11 * m22 + k22 * m11)
    c = k11 * k22 - k12 * k21
    discriminant = b * b - 4.0 * a * c
    if discriminant < 0.0:
        raise ValueError("The inherited 2-DOF eigenproblem has complex roots.")
    root = math.sqrt(discriminant)
    values_out = sorted(((-b - root) / (2.0 * a), (-b + root) / (2.0 * a)))
    return values_out[0], values_out[1]


def normalized_characteristic_residual(
    eigenvalue: float, k11: float, k12: float, k21: float, k22: float,
    m11: float, m22: float,
) -> float:
    """Scale-free residual of det(K-lambda M)=0."""
    values = (eigenvalue, k11, k12, k21, k22, m11, m22)
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("Characteristic residual inputs must be finite.")
    lam, k11, k12, k21, k22, m11, m22 = map(float, values)
    a = (k11 - lam * m11) * (k22 - lam * m22)
    b = k12 * k21
    scale = max(abs(a), abs(b), 1.0)
    return abs(a - b) / scale
