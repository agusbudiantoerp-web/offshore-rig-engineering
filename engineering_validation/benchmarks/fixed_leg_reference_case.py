"""End-to-end illustrative fixed-leg jacket Morison load case.

This is a reference calculation only. All default wave and hydrodynamic inputs
are explicit assumptions, not project data or code design criteria.
"""
from __future__ import annotations

import math
import numpy as np

from .fixed_leg_reference_geometry import build_four_leg_jacket_reference
from .fixed_leg_member_loads import member_morison_wrench, assemble_member_wrenches


def finite_depth_wave_number_si(*, period_s: float, water_depth_m: float,
                                gravity: float = 9.81,
                                tolerance: float = 1e-12) -> float:
    """Solve omega²=g*k*tanh(kh) by bisection in SI units."""
    if not all(math.isfinite(v) and v > 0 for v in (period_s, water_depth_m, gravity, tolerance)):
        raise ValueError("period, depth, gravity and tolerance must be positive.")
    omega = 2.0 * math.pi / period_s
    target = omega**2 / gravity
    lo, hi = 0.0, max(target + 1.0 / water_depth_m, 1.0 / water_depth_m)
    while hi * math.tanh(hi * water_depth_m) < target:
        hi *= 2.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        residual = mid * math.tanh(mid * water_depth_m) - target
        if abs(residual) <= tolerance * max(target, 1.0):
            return mid
        if residual > 0:
            hi = mid
        else:
            lo = mid
    raise RuntimeError("finite-depth wave-number solver did not converge.")


def evaluate_fixed_leg_reference_case(
    *, water_depth_m: float = 61.0, wave_height_m: float = 11.6,
    wave_period_s: float = 15.4, leg_spacing_m: float = 30.0,
    bay_count: int = 3, leg_diameter_m: float = 1.8,
    brace_diameter_m: float = 0.9, cd: float = 1.0, cm: float = 2.0,
    rho_kg_m3: float = 1031.0, phase: str = "crest",
    current_velocity_m_s: float = 0.0, quadrature_points: int = 48,
) -> dict:
    """Evaluate every reference member at one declared wave phase.

    phase='crest' evaluates t=0 (maximum positive horizontal velocity);
    phase='quarter_period' evaluates t=T/4 (maximum negative acceleration).
    Member force and moment are integrated about the seabed origin (0,0,-h).
    """
    if not all(math.isfinite(v) and v > 0 for v in
               (water_depth_m, wave_height_m, wave_period_s, leg_spacing_m,
                leg_diameter_m, brace_diameter_m, rho_kg_m3)):
        raise ValueError("geometry, wave and density inputs must be positive.")
    if not all(math.isfinite(v) and v >= 0 for v in (cd, cm, current_velocity_m_s)):
        raise ValueError("Cd, Cm and current speed must be nonnegative.")
    if phase not in ("crest", "quarter_period"):
        raise ValueError("phase must be 'crest' or 'quarter_period'.")
    model = build_four_leg_jacket_reference(
        water_depth_m=water_depth_m, leg_spacing_m=leg_spacing_m,
        bay_count=bay_count, leg_diameter_m=leg_diameter_m,
        brace_diameter_m=brace_diameter_m,
    )
    period = wave_period_s
    omega = 2.0 * math.pi / period
    k = finite_depth_wave_number_si(period_s=period, water_depth_m=water_depth_m)
    wavelength = 2.0 * math.pi / k
    wave_screening = {
        "relative_wave_height_H_over_h": wave_height_m / water_depth_m,
        "wave_steepness_H_over_L": wave_height_m / wavelength,
        "relative_depth_kh": k * water_depth_m,
        "wavelength_m": wavelength,
        "interpretation": (
            "Dimensionless screening indicators only; they do not establish "
            "Airy-theory validity or wave-breaking limits."
        ),
    }
    amplitude = wave_height_m / 2.0
    time = 0.0 if phase == "crest" else period / 4.0
    node_map = {n.id: np.array([n.x, n.y, n.z], dtype=float) for n in model.nodes}
    origin = np.array([0.0, 0.0, -water_depth_m])
    rows = []
    results = []
    for member in model.members:
        wrench = member_morison_wrench(
            node_map[member.start], node_map[member.end],
            diameter=member.diameter_m, cd=cd, cm=cm, rho=rho_kg_m3,
            water_depth=water_depth_m, time=time, wave_amplitude=amplitude,
            omega=omega, wave_number=k, current_velocity=current_velocity_m_s,
            quadrature_points=quadrature_points, origin=origin,
        )
        results.append(wrench)
        force = np.asarray(wrench["force"])
        moment = np.asarray(wrench["moment"])
        rows.append({
            "member_id": member.id, "type": member.kind,
            "diameter_m": member.diameter_m,
            "submerged_length_m": float(wrench["submerged_length"]),
            "Fx_N": float(force[0]), "Fy_N": float(force[1]), "Fz_N": float(force[2]),
            "Mx_Nm": float(moment[0]), "My_Nm": float(moment[1]), "Mz_Nm": float(moment[2]),
            "force_magnitude_N": float(np.linalg.norm(force)),
        })
    total = assemble_member_wrenches(results)
    total_force = np.asarray(total["force"])
    total_moment = np.asarray(total["moment"])
    return {
        "model": model,
        "member_loads": rows,
        "wave": {"water_depth_m": water_depth_m, "wave_height_m": wave_height_m,
                 "wave_period_s": wave_period_s, "wave_number_m_inv": k,
                 "phase": phase, "time_s": time, "Cd": cd, "Cm": cm,
                 "current_velocity_m_s": current_velocity_m_s,
                 "density_kg_m3": rho_kg_m3},
        "global_resultant": {
            "Fx_N": float(total_force[0]), "Fy_N": float(total_force[1]),
            "Fz_N": float(total_force[2]), "Mx_Nm": float(total_moment[0]),
            "My_Nm": float(total_moment[1]), "Mz_Nm": float(total_moment[2]),
            "force_magnitude_N": float(np.linalg.norm(total_force)),
            "moment_magnitude_Nm": float(np.linalg.norm(total_moment)),
            "endpoint_force_conservation_residual_N": float(np.linalg.norm(total["force_residual"])),
            "moment_reference_origin_m": origin.tolist(),
        },
        "wave_screening": wave_screening,
        "model_class": "ILLUSTRATIVE_REFERENCE_ONLY",
        "limitations": [
            "Dimensionless wave indicators are reported for review; no universal validity threshold is applied.",
            "No structural stiffness, support reactions, member stress or code check is calculated.",
            "Endpoint force interpolation is for resultant-force conservation, not consistent beam-end loads.",
            "Wave kinematics use linear Airy theory and a single regular wave phase.",
            "No wave-current interaction, diffraction, shielding, marine growth or structural dynamics.",
        ],
    }
