"""Frame-consistency diagnostic for anisotropic pipe hydrodynamic drag.

Independent audit helper; not wired into the inherited PDE notebook and does
not select or certify hydrodynamic drag coefficients.
"""
from __future__ import annotations
import numpy as np

def anisotropic_drag_global(rotation_local_to_global, velocity_global, current_global, diameter, water_density, drag_coefficients_local):
    """Evaluate anisotropic quadratic drag in the pipe-local frame, then rotate globally.

    Coefficient order is axial, local transverse 1, local transverse 2. The
    transverse quadratic term uses the magnitude of the two-component local
    transverse velocity, matching the inherited Morison-style decomposition.
    Coefficient selection and full Morison-model validity are outside scope.
    """
    try:
        rotation = np.asarray(rotation_local_to_global, dtype=float)
        velocity = np.asarray(velocity_global, dtype=float)
        current = np.asarray(current_global, dtype=float)
        coefficients = np.asarray(drag_coefficients_local, dtype=float)
        diameter = float(diameter)
        water_density = float(water_density)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Drag inputs must be representable finite numbers") from exc
    if rotation.shape != (3, 3):
        raise ValueError("rotation_local_to_global must be a 3x3 matrix")
    if velocity.shape != (3,) or current.shape != (3,):
        raise ValueError("velocity_global and current_global must be 3-vectors")
    if coefficients.shape != (3,):
        raise ValueError("drag_coefficients_local must contain three values")
    if not all(np.isfinite(value).all() for value in (rotation, velocity, current, coefficients)):
        raise ValueError("Drag inputs must be finite")
    if not np.isfinite(diameter) or diameter <= 0.0:
        raise ValueError("diameter must be positive and finite")
    if not np.isfinite(water_density) or water_density <= 0.0:
        raise ValueError("water_density must be positive and finite")
    if np.any(coefficients < 0.0):
        raise ValueError("drag coefficients must be nonnegative")
    if not np.allclose(rotation.T @ rotation, np.eye(3), rtol=1e-10, atol=1e-10):
        raise ValueError("rotation matrix must be orthonormal")
    if not np.isclose(np.linalg.det(rotation), 1.0, rtol=1e-10, atol=1e-10):
        raise ValueError("rotation matrix must be proper with determinant +1")
    velocity_local = rotation.T @ (velocity - current)
    with np.errstate(over="ignore", invalid="ignore"):
        transverse_speed = np.linalg.norm(velocity_local[1:])
        drag_shape = np.array([
            abs(velocity_local[0]) * velocity_local[0],
            transverse_speed * velocity_local[1],
            transverse_speed * velocity_local[2],
        ])
        drag_local = 0.5 * diameter * water_density * coefficients * drag_shape
        drag_global = rotation @ drag_local
    if not np.isfinite(drag_global).all():
        raise FloatingPointError("Derived hydrodynamic drag is outside the finite numeric range")
    return drag_global
