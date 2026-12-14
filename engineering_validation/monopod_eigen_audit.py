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



def inherited_monopod_matrices(
    *,
    soil_sliding_base_n_per_m: float,
    soil_rocking_base_nm: float,
    sliding_frequency_coefficient: float,
    rocking_frequency_coefficient: float,
    evaluation_frequency_rad_s: float,
    structural_virtual_mass_kg: float,
    structural_actual_mass_kg: float,
    buoyant_mass_kg: float,
    virtual_inertia_kg_m2: float,
    actual_inertia_ratio: float,
    actual_mass_height_m: float,
    buoyant_mass_height_m: float,
    gravity_m_s2: float,
) -> tuple[tuple[tuple[float, float], tuple[float, float]],
           tuple[tuple[float, float], tuple[float, float]]]:
    """Rebuild the notebook's M and K from primitive inputs, preserving its formulas.

    Coordinate order is inherited as [lateral translation, rotation].
    This is a transcription/checking utility, not a physical model endorsement.
    """
    values = (
        soil_sliding_base_n_per_m, soil_rocking_base_nm,
        sliding_frequency_coefficient, rocking_frequency_coefficient,
        evaluation_frequency_rad_s, structural_virtual_mass_kg,
        structural_actual_mass_kg, buoyant_mass_kg,
        virtual_inertia_kg_m2, actual_inertia_ratio,
        actual_mass_height_m, buoyant_mass_height_m, gravity_m_s2,
    )
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("All monopod primitive inputs must be finite.")
    if min(
        soil_sliding_base_n_per_m, soil_rocking_base_nm,
        structural_virtual_mass_kg, virtual_inertia_kg_m2,
        actual_mass_height_m, buoyant_mass_height_m, gravity_m_s2,
    ) <= 0:
        raise ValueError("Stiffness, mass, inertia, heights, and gravity must be positive.")
    if min(structural_actual_mass_kg, buoyant_mass_kg) < 0:
        raise ValueError("Actual and buoyant masses cannot be negative.")
    if actual_inertia_ratio <= 0:
        raise ValueError("Actual-to-virtual inertia ratio must be positive.")

    omega = evaluation_frequency_rad_s
    k1 = soil_sliding_base_n_per_m * (
        1.0 - sliding_frequency_coefficient * omega
    )
    ktheta = soil_rocking_base_nm * (
        1.0 - rocking_frequency_coefficient * omega
    )
    j0 = actual_inertia_ratio * virtual_inertia_kg_m2
    gravity_rocking = (
        ktheta
        - structural_actual_mass_kg * gravity_m_s2 * actual_mass_height_m
        + buoyant_mass_kg * gravity_m_s2 * buoyant_mass_height_m
    )
    mass_matrix = (
        (structural_virtual_mass_kg, 0.0),
        (0.0, virtual_inertia_kg_m2),
    )
    stiffness_matrix = (
        (j0 / virtual_inertia_kg_m2 * k1,
         -structural_virtual_mass_kg * actual_mass_height_m
         / virtual_inertia_kg_m2 * gravity_rocking),
        (-actual_mass_height_m * k1, gravity_rocking),
    )
    return mass_matrix, stiffness_matrix
