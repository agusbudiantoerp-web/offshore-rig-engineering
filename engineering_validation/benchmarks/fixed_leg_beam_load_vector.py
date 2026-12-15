"""Consistent 3D Euler-Bernoulli beam load vector from sampled line loads.

The element uses 12 local DOFs in the order
[u1, v1, w1, rx1, ry1, rz1, u2, v2, w2, rx2, ry2, rz2].
Local x follows start -> end. Local y/z are generated from a reference axis.

This module performs load interpolation and coordinate transformation only.
It does not assemble stiffness, solve structural response, model shear
flexibility, or establish project/design validity. Distributed loads are
supplied as global force per unit member length at integration points.
"""
from __future__ import annotations

import math
import numpy as np


def _vector3(value: np.ndarray, name: str) -> np.ndarray:
    result = np.asarray(value, dtype=float)
    if result.shape != (3,) or not np.isfinite(result).all():
        raise ValueError(f"{name} must be a finite 3-vector.")
    return result


def local_beam_frame_3d(
    start: np.ndarray,
    end: np.ndarray,
    *,
    reference_axis: np.ndarray | None = None,
) -> dict[str, np.ndarray | float]:
    """Return a right-handed local frame; rotation rows map global to local."""
    a = _vector3(start, "start")
    b = _vector3(end, "end")
    delta = b - a
    length = float(np.linalg.norm(delta))
    if not math.isfinite(length) or length <= 1e-12:
        raise ValueError("beam length must be positive and nonzero.")
    ex = delta / length

    if reference_axis is None:
        candidate = np.array([0.0, 0.0, 1.0])
        if abs(float(np.dot(candidate, ex))) > 0.9:
            candidate = np.array([0.0, 1.0, 0.0])
    else:
        candidate = _vector3(reference_axis, "reference_axis")
        if np.linalg.norm(candidate) <= 1e-12:
            raise ValueError("reference_axis must be nonzero.")

    ey_raw = np.cross(candidate, ex)
    ey_norm = float(np.linalg.norm(ey_raw))
    if ey_norm <= 1e-10:
        raise ValueError("reference_axis must not be parallel to the beam axis.")
    ey = ey_raw / ey_norm
    ez = np.cross(ex, ey)
    rotation = np.vstack((ex, ey, ez))
    if not np.allclose(rotation @ rotation.T, np.eye(3), rtol=1e-12, atol=1e-12):
        raise ArithmeticError("constructed beam frame is not orthonormal.")
    if np.linalg.det(rotation) <= 0.0:
        raise ArithmeticError("constructed beam frame is not right-handed.")
    return {"length": length, "rotation_global_to_local": rotation,
            "local_axes_global": rotation.T}


def _hermite_bending_shapes(xi: np.ndarray, length: float) -> tuple[np.ndarray, ...]:
    """Euler-Bernoulli displacement shapes for transverse v and w."""
    x = np.asarray(xi, dtype=float)
    n1 = 1.0 - 3.0 * x**2 + 2.0 * x**3
    n2 = length * (x - 2.0 * x**2 + x**3)
    n3 = 3.0 * x**2 - 2.0 * x**3
    n4 = length * (-x**2 + x**3)
    return n1, n2, n3, n4


def consistent_beam_load_vector_3d(
    start: np.ndarray,
    end: np.ndarray,
    sample_positions_global: np.ndarray,
    distributed_forces_global: np.ndarray,
    integration_weights_m: np.ndarray,
    *,
    reference_axis: np.ndarray | None = None,
) -> dict[str, np.ndarray | float]:
    """Integrate sampled line loads into a 12-DOF consistent nodal load vector.

    distributed_forces_global[i] is force per unit member length [N/m].
    integration_weights_m[i] is the corresponding quadrature weight [m].
    Sample positions must lie on the straight element between its end nodes.

    Euler-Bernoulli Hermite interpolation is used for the two bending planes;
    axial displacement uses linear interpolation. The returned global vector
    is work-conjugate to global nodal translations and rotations.
    """
    frame = local_beam_frame_3d(start, end, reference_axis=reference_axis)
    a = _vector3(start, "start")
    b = _vector3(end, "end")
    length = float(frame["length"])
    rotation = np.asarray(frame["rotation_global_to_local"], dtype=float)

    positions = np.asarray(sample_positions_global, dtype=float)
    forces = np.asarray(distributed_forces_global, dtype=float)
    weights = np.asarray(integration_weights_m, dtype=float)
    if positions.ndim != 2 or positions.shape[1:] != (3,) or positions.shape[0] < 1:
        raise ValueError("sample_positions_global must have shape (n, 3), n >= 1.")
    if forces.shape != positions.shape:
        raise ValueError("distributed_forces_global must have the same shape as positions.")
    if weights.shape != (positions.shape[0],):
        raise ValueError("integration_weights_m must have shape (n,).")
    if not np.isfinite(positions).all() or not np.isfinite(forces).all():
        raise ValueError("sample positions and distributed forces must be finite.")
    if not np.isfinite(weights).all() or np.any(weights < 0.0) or not np.any(weights > 0.0):
        raise ValueError("integration weights must be finite, nonnegative, and not all zero.")

    ex = rotation[0]
    rel = positions - a[None, :]
    xi = (rel @ ex) / length
    projected = a[None, :] + xi[:, None] * (length * ex)[None, :]
    off_axis = np.linalg.norm(positions - projected, axis=1)
    geometric_tol = max(1e-10, 1e-8 * length)
    if np.any(off_axis > geometric_tol):
        raise ValueError("all quadrature positions must lie on the beam centerline.")
    if np.any(xi < -1e-10) or np.any(xi > 1.0 + 1e-10):
        raise ValueError("quadrature positions must lie between the beam end nodes.")
    xi = np.clip(xi, 0.0, 1.0)

    local_forces = forces @ rotation.T
    local_load = np.zeros(12, dtype=float)
    n1, n2, n3, n4 = _hermite_bending_shapes(xi, length)

    local_load[0] += float(np.dot(weights, (1.0 - xi) * local_forces[:, 0]))
    local_load[6] += float(np.dot(weights, xi * local_forces[:, 0]))

    qy = local_forces[:, 1]
    local_load[1] += float(np.dot(weights, n1 * qy))
    local_load[5] += float(np.dot(weights, n2 * qy))
    local_load[7] += float(np.dot(weights, n3 * qy))
    local_load[11] += float(np.dot(weights, n4 * qy))

    qz = local_forces[:, 2]
    local_load[2] += float(np.dot(weights, n1 * qz))
    local_load[4] -= float(np.dot(weights, n2 * qz))
    local_load[8] += float(np.dot(weights, n3 * qz))
    local_load[10] -= float(np.dot(weights, n4 * qz))

    transform = np.zeros((12, 12), dtype=float)
    for offset in (0, 6):
        transform[offset:offset + 3, offset:offset + 3] = rotation
        transform[offset + 3:offset + 6, offset + 3:offset + 6] = rotation
    global_load = transform.T @ local_load

    resultant_force = np.sum(forces * weights[:, None], axis=0)
    resultant_moment_about_start = np.sum(
        np.cross(positions - a[None, :], forces * weights[:, None]), axis=0
    )
    nodal_force_global = global_load[[0, 1, 2]] + global_load[[6, 7, 8]]
    nodal_moment_global = (
        global_load[[3, 4, 5]] + global_load[[9, 10, 11]]
        + np.cross(b - a, global_load[[6, 7, 8]])
    )
    return {
        "local_load_vector": local_load,
        "global_load_vector": global_load,
        "rotation_global_to_local": rotation,
        "length_m": length,
        "integrated_force_global_N": resultant_force,
        "integrated_moment_about_start_global_Nm": resultant_moment_about_start,
        "nodal_force_global_N": nodal_force_global,
        "nodal_moment_about_start_global_Nm": nodal_moment_global,
        "force_equilibrium_residual_N": nodal_force_global - resultant_force,
        "moment_equilibrium_residual_Nm": nodal_moment_global - resultant_moment_about_start,
        "formulation": "3D_EULER_BERNOULLI_2_NODE_12_DOF",
    }
