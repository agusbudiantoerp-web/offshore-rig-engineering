"""Independent generalized-coordinate vessel mass diagnostics.

Uses the reviewed PDE notebook convention R = Ry(theta) @ Rx(phi) @ Rz(psi)
and its body-frame Jacobian J = block_diag(R.T, R.T @ Pi_e). These helpers
are diagnostic references only and are not wired into the inherited solver.
"""
from __future__ import annotations

import numpy as np

from .pde_vessel_kinematics import rotation_matrix, euler_rate_to_spatial_omega


def generalized_velocity_jacobian(phi: float, theta: float, psi: float) -> np.ndarray:
    """Map [spatial translation rate, Euler rates] to body-frame 6-DOF nu."""
    angles = np.asarray([phi, theta, psi], dtype=float)
    if not np.isfinite(angles).all():
        raise ValueError("Euler angles must be finite")
    rt = rotation_matrix(phi, theta, psi).T
    pi_e = euler_rate_to_spatial_omega(phi, theta)
    jacobian = np.zeros((6, 6), dtype=float)
    jacobian[:3, :3] = rt
    jacobian[3:, 3:] = rt @ pi_e
    return jacobian


def generalized_mass_matrix(body_mass: np.ndarray, phi: float, theta: float,
                             psi: float) -> np.ndarray:
    """Return J.T @ M_body @ J after validating a finite 6x6 body mass."""
    mass = np.asarray(body_mass, dtype=float)
    if mass.shape != (6, 6) or not np.isfinite(mass).all():
        raise ValueError("body_mass must be a finite 6x6 matrix")
    jacobian = generalized_velocity_jacobian(phi, theta, psi)
    return jacobian.T @ mass @ jacobian


def vessel_mass_mapping_diagnostic(body_mass: np.ndarray, phi: float,
                                   theta: float, psi: float,
                                   generalized_rates: np.ndarray) -> dict:
    """Check determinant/conditioning and kinetic-energy mapping identity."""
    mass = np.asarray(body_mass, dtype=float)
    rates = np.asarray(generalized_rates, dtype=float)
    if mass.shape != (6, 6) or not np.isfinite(mass).all():
        raise ValueError("body_mass must be a finite 6x6 matrix")
    if rates.shape != (6,) or not np.isfinite(rates).all():
        raise ValueError("generalized_rates must be a finite length-6 vector")
    jacobian = generalized_velocity_jacobian(phi, theta, psi)
    mapped_rates = jacobian @ rates
    generalized_mass = jacobian.T @ mass @ jacobian
    energy_body = float(mapped_rates @ mass @ mapped_rates)
    energy_generalized = float(rates @ generalized_mass @ rates)
    return {
        "jacobian_determinant": float(np.linalg.det(jacobian)),
        "expected_abs_determinant": float(abs(np.cos(phi))),
        "jacobian_condition_number": float(np.linalg.cond(jacobian)),
        "kinetic_energy_body": energy_body,
        "kinetic_energy_generalized": energy_generalized,
        "kinetic_energy_absolute_residual": abs(energy_body - energy_generalized),
    }
