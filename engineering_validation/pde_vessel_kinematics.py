"""Independent kinematic identities for the reviewed PDE vessel Euler map.

Convention is taken literally from the reviewed notebook:
R = Ry(theta) @ Rx(phi) @ Rz(psi). The helper checks algebraic identities
only; it does not establish that this convention matches the external vessel
data source or all structural model frames.
"""
from __future__ import annotations

import numpy as np


def _finite_vector(values, name: str, size: int) -> np.ndarray:
    """Normalize a fixed-size finite numeric vector or fail closed."""
    try:
        result = np.asarray(values, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain finite numeric values") from exc
    if result.shape != (size,) or not np.isfinite(result).all():
        raise ValueError(f"{name} must be a finite length-{size} vector")
    return result


def rotation_matrix(phi: float, theta: float, psi: float) -> np.ndarray:
    angles = _finite_vector([phi, theta, psi], "Euler angles", 3)
    phi, theta, psi = angles
    cphi, sphi = np.cos(phi), np.sin(phi)
    ctheta, stheta = np.cos(theta), np.sin(theta)
    cpsi, spsi = np.cos(psi), np.sin(psi)
    cx = np.array([[1.0, 0.0, 0.0], [0.0, cphi, -sphi], [0.0, sphi, cphi]])
    cy = np.array([[ctheta, 0.0, stheta], [0.0, 1.0, 0.0], [-stheta, 0.0, ctheta]])
    cz = np.array([[cpsi, -spsi, 0.0], [spsi, cpsi, 0.0], [0.0, 0.0, 1.0]])
    return cy @ cx @ cz


def euler_rate_to_spatial_omega(phi: float, theta: float) -> np.ndarray:
    phi, theta = _finite_vector([phi, theta], "Euler angles", 2)
    return np.array([
        [np.cos(theta), 0.0, np.cos(phi) * np.sin(theta)],
        [0.0, 1.0, -np.sin(phi)],
        [-np.sin(theta), 0.0, np.cos(phi) * np.cos(theta)],
    ])


def euler_rate_map_derivative(phi: float, theta: float, dphi: float, dtheta: float) -> np.ndarray:
    phi, theta, dphi, dtheta = _finite_vector(
        [phi, theta, dphi, dtheta], "Euler angles and rates", 4
    )
    return np.array([
        [-np.sin(theta) * dtheta, 0.0,
         -np.sin(phi) * dphi * np.sin(theta) + np.cos(phi) * np.cos(theta) * dtheta],
        [0.0, 0.0, -np.cos(phi) * dphi],
        [-np.cos(theta) * dtheta, 0.0,
         -np.sin(phi) * dphi * np.cos(theta) - np.cos(phi) * np.sin(theta) * dtheta],
    ])


def skew(vector: np.ndarray) -> np.ndarray:
    x, y, z = _finite_vector(vector, "vector", 3)
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def rotation_kinematic_residual(phi: float, theta: float, psi: float,
                                euler_rates: np.ndarray) -> float:
    """Residual of Rdot R.T = skew(Phi*qdot), using centered differences."""
    rates = _finite_vector(euler_rates, "euler_rates", 3)
    angles = _finite_vector([phi, theta, psi], "Euler angles", 3)
    phi, theta, psi = angles
    eps = 1e-6
    plus = rotation_matrix(phi + eps*rates[0], theta + eps*rates[1], psi + eps*rates[2])
    minus = rotation_matrix(phi - eps*rates[0], theta - eps*rates[1], psi - eps*rates[2])
    r = rotation_matrix(phi, theta, psi)
    rdot = (plus - minus) / (2.0 * eps)
    predicted = skew(euler_rate_to_spatial_omega(phi, theta) @ rates)
    return float(np.linalg.norm(rdot @ r.T - predicted, ord="fro"))


def euler_map_derivative_residual(phi: float, theta: float,
                                  euler_rates: np.ndarray) -> float:
    rates = _finite_vector(euler_rates, "euler_rates", 3)
    phi, theta = _finite_vector([phi, theta], "Euler angles", 2)
    eps = 1e-6
    plus = euler_rate_to_spatial_omega(phi + eps*rates[0], theta + eps*rates[1])
    minus = euler_rate_to_spatial_omega(phi - eps*rates[0], theta - eps*rates[1])
    numerical = (plus - minus) / (2.0 * eps)
    analytic = euler_rate_map_derivative(phi, theta, rates[0], rates[1])
    return float(np.linalg.norm(numerical - analytic, ord="fro"))
