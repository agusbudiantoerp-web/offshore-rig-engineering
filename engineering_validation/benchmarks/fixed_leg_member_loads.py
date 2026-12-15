"""Independent member-wise Morison load and global equilibrium reference.

SI units: m, s, N, kg, kg/m^3. SWL is z=0 and seabed z=-water_depth.
This utility is geometry-driven and is not wired to the fixed-leg notebook.
"""
from __future__ import annotations

import math
import numpy as np
from numpy.polynomial.legendre import leggauss


def airy_horizontal_kinematics(
    z: np.ndarray, time: float, *, wave_amplitude: float, omega: float,
    wave_number: float, water_depth: float, gravity: float = 9.81,
) -> tuple[np.ndarray, np.ndarray]:
    """Return horizontal fluid velocity and acceleration at elevations z."""
    zz = np.asarray(z, dtype=float)
    if not np.isfinite(zz).all() or not math.isfinite(time):
        raise ValueError("coordinates and time must be finite.")
    if not all(math.isfinite(v) and v > 0 for v in
               (wave_amplitude, omega, wave_number, water_depth, gravity)):
        raise ValueError("wave inputs must be finite and positive.")
    if np.any(zz < -water_depth) or np.any(zz > 0):
        raise ValueError("kinematic elevations must lie between seabed and SWL.")
    phase = omega * time
    shape = np.cosh(wave_number * (zz + water_depth)) / np.sinh(wave_number * water_depth)
    velocity = wave_amplitude * omega * shape * np.cos(phase)
    acceleration = -wave_amplitude * omega**2 * shape * np.sin(phase)
    return velocity, acceleration


def member_morison_wrench(
    start: np.ndarray, end: np.ndarray, *, diameter: float, cd: float, cm: float,
    rho: float, water_depth: float, time: float, wave_amplitude: float,
    omega: float, wave_number: float, current_velocity: float = 0.0,
    quadrature_points: int = 48, origin: np.ndarray | None = None,
) -> dict[str, np.ndarray | float]:
    """Integrate cross-flow Morison force on a straight circular member.

    Returns total force [N], moment about origin [N m], submerged length [m],
    and equivalent endpoint forces [N] for linear axial interpolation. For
    beam-end moments, use the structure's actual beam shape functions separately.
    """
    a = np.asarray(start, dtype=float)
    b = np.asarray(end, dtype=float)
    o = np.zeros(3) if origin is None else np.asarray(origin, dtype=float)
    if a.shape != (3,) or b.shape != (3,) or o.shape != (3,):
        raise ValueError("start, end and origin must be 3-vectors.")
    if not all(np.isfinite(x).all() for x in (a, b, o)):
        raise ValueError("member coordinates must be finite.")
    if not all(math.isfinite(v) and v > 0 for v in (diameter, rho, water_depth)):
        raise ValueError("diameter, density and water depth must be positive.")
    if not all(math.isfinite(v) and v >= 0 for v in (cd, cm, current_velocity)):
        raise ValueError("Cd, Cm and current speed must be nonnegative.")
    if quadrature_points < 2:
        raise ValueError("at least two quadrature points are required.")
    vec = b - a
    length = float(np.linalg.norm(vec))
    if length <= 0:
        raise ValueError("member length must be positive.")
    axis = vec / length
    # Clip member parameter s in [0,1] to submerged elevations -h <= z <= 0.
    s0, s1 = 0.0, 1.0
    dz = vec[2]
    if abs(dz) < 1e-14:
        if not (-water_depth <= a[2] <= 0):
            return {"force": np.zeros(3), "moment": np.zeros(3),
                    "submerged_length": 0.0, "end_force_start": np.zeros(3),
                    "end_force_end": np.zeros(3),
                    "sample_positions_global": np.empty((0, 3)),
                    "distributed_forces_global": np.empty((0, 3)),
                    "integration_weights_m": np.empty(0)}
    else:
        sa = (-water_depth - a[2]) / dz
        sb = (0.0 - a[2]) / dz
        lower, upper = sorted((sa, sb))
        s0, s1 = max(0.0, lower), min(1.0, upper)
        if s1 <= s0:
            return {"force": np.zeros(3), "moment": np.zeros(3),
                    "submerged_length": 0.0, "end_force_start": np.zeros(3),
                    "end_force_end": np.zeros(3),
                    "sample_positions_global": np.empty((0, 3)),
                    "distributed_forces_global": np.empty((0, 3)),
                    "integration_weights_m": np.empty(0)}
    nodes, weights = leggauss(quadrature_points)
    ss = s0 + (nodes + 1.0) * 0.5 * (s1 - s0)
    ds_weights = weights * 0.5 * (s1 - s0) * length
    xyz = a[None, :] + ss[:, None] * vec[None, :]
    u, acc = airy_horizontal_kinematics(
        xyz[:, 2], time, wave_amplitude=wave_amplitude, omega=omega,
        wave_number=wave_number, water_depth=water_depth,
    )
    flow = np.column_stack((u + current_velocity, np.zeros_like(u), np.zeros_like(u)))
    accel = np.column_stack((acc, np.zeros_like(acc), np.zeros_like(acc)))
    projector = np.eye(3) - np.outer(axis, axis)
    flow_perp = flow @ projector.T
    accel_perp = accel @ projector.T
    speed = np.linalg.norm(flow_perp, axis=1)
    area = math.pi * diameter**2 / 4.0
    q = (0.5 * rho * cd * diameter * speed[:, None] * flow_perp
         + rho * cm * area * accel_perp)
    weighted_q = q * ds_weights[:, None]
    total_force = weighted_q.sum(axis=0)
    total_moment = np.cross(xyz - o[None, :], weighted_q).sum(axis=0)
    n_start = (1.0 - ss)[:, None]
    n_end = ss[:, None]
    return {
        "force": total_force,
        "moment": total_moment,
        "submerged_length": float((s1 - s0) * length),
        "end_force_start": (n_start * weighted_q).sum(axis=0),
        "end_force_end": (n_end * weighted_q).sum(axis=0),
        # Preserve actual quadrature data for work-conjugate beam load projection.
        "sample_positions_global": xyz,
        "distributed_forces_global": q,
        "integration_weights_m": ds_weights,
    }


def assemble_member_wrenches(member_results: list[dict], *, force_tolerance: float = 1e-9) -> dict[str, np.ndarray]:
    """Sum member resultants and check equivalent endpoint force conservation."""
    if not member_results:
        raise ValueError("at least one member result is required.")
    force = np.sum([np.asarray(x["force"], float) for x in member_results], axis=0)
    moment = np.sum([np.asarray(x["moment"], float) for x in member_results], axis=0)
    endpoint_force = np.sum([
        np.asarray(x["end_force_start"], float) + np.asarray(x["end_force_end"], float)
        for x in member_results
    ], axis=0)
    residual = endpoint_force - force
    scale = max(float(np.linalg.norm(force)), 1.0)
    if np.linalg.norm(residual) > force_tolerance * scale:
        raise ArithmeticError("member endpoint force assembly does not conserve resultant force.")
    return {"force": force, "moment": moment, "endpoint_force": endpoint_force,
            "force_residual": residual}


def wrench_equilibrium_residual(
    applied_force: np.ndarray, applied_moment: np.ndarray,
    resisting_force: np.ndarray, resisting_moment: np.ndarray,
) -> dict[str, float]:
    """Return global force and moment residual norms for an assembled model."""
    vectors = [np.asarray(x, dtype=float) for x in
               (applied_force, applied_moment, resisting_force, resisting_moment)]
    if any(x.shape != (3,) or not np.isfinite(x).all() for x in vectors):
        raise ValueError("all equilibrium inputs must be finite 3-vectors.")
    rf = vectors[0] + vectors[2]
    rm = vectors[1] + vectors[3]
    return {"force_residual_norm_N": float(np.linalg.norm(rf)),
            "moment_residual_norm_Nm": float(np.linalg.norm(rm))}
