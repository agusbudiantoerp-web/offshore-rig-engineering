"""Assemble Morison loading into consistent beam-end vectors for a jacket.

This is an illustrative load-projection benchmark, not a structural solver.
It assembles external nodal load vectors only; no stiffness, restraints,
support reactions, stresses, code checks, or design approval are produced.
All quantities use SI units.
"""
from __future__ import annotations

import math
import numpy as np

from .fixed_leg_beam_load_vector import consistent_beam_load_vector_3d
from .fixed_leg_member_loads import member_morison_wrench


def evaluate_fixed_leg_jacket_beam_loads(
    model,
    *,
    wave_height_m: float,
    wave_period_s: float,
    cd: float,
    cm: float,
    rho_kg_m3: float,
    phase: str = "crest",
    current_velocity_m_s: float = 0.0,
    quadrature_points: int = 48,
    gravity_m_s2: float = 9.81,
) -> dict:
    """Project every member's sampled Morison load into a 12-DOF beam vector.

    Nodal vectors are assembled by node ID. The global wrench reconstructed
    from assembled nodal forces/couples is checked against direct integration
    of all distributed loads about the global origin.
    """
    model.validate()
    scalar_positive = (wave_height_m, wave_period_s, rho_kg_m3, gravity_m_s2)
    if not all(math.isfinite(v) and v > 0.0 for v in scalar_positive):
        raise ValueError("wave height, period, density and gravity must be positive.")
    if not all(math.isfinite(v) and v >= 0.0 for v in (cd, cm, current_velocity_m_s)):
        raise ValueError("Cd, Cm and current speed must be finite and nonnegative.")
    if phase not in ("crest", "quarter_period"):
        raise ValueError("phase must be 'crest' or 'quarter_period'.")
    if (
        isinstance(quadrature_points, (bool, np.bool_))
        or not isinstance(quadrature_points, (int, np.integer))
        or quadrature_points < 2
    ):
        raise ValueError("quadrature_points must be an integer >= 2 (boolean is invalid).")

    node_xyz = {
        node.id: np.array([node.x, node.y, node.z], dtype=float)
        for node in model.nodes
    }
    node_loads = {node_id: np.zeros(6, dtype=float) for node_id in node_xyz}
    omega = 2.0 * math.pi / wave_period_s
    # Wave number is supplied by the same finite-depth dispersion relation
    # used by the jacket reference-case benchmark.
    from .fixed_leg_reference_case import finite_depth_wave_number_si
    wave_number = finite_depth_wave_number_si(
        period_s=wave_period_s, water_depth_m=model.water_depth_m,
        gravity=gravity_m_s2,
    )
    time_s = 0.0 if phase == "crest" else wave_period_s / 4.0
    origin = np.zeros(3, dtype=float)
    member_rows = []
    member_vectors = {}
    direct_force = np.zeros(3, dtype=float)
    direct_moment = np.zeros(3, dtype=float)
    # Independently re-integrate the raw quadrature arrays rather than relying
    # on the wrench totals returned by member_morison_wrench.
    sampled_force = np.zeros(3, dtype=float)
    sampled_moment = np.zeros(3, dtype=float)

    for member in model.members:
        start = node_xyz[member.start]
        end = node_xyz[member.end]
        wrench = member_morison_wrench(
            start, end, diameter=member.diameter_m, cd=cd, cm=cm,
            rho=rho_kg_m3, water_depth=model.water_depth_m, time=time_s,
            wave_amplitude=wave_height_m / 2.0, omega=omega,
            wave_number=wave_number, current_velocity=current_velocity_m_s,
            quadrature_points=quadrature_points, origin=origin,
        )
        positions = np.asarray(wrench["sample_positions_global"], dtype=float)
        distributed = np.asarray(wrench["distributed_forces_global"], dtype=float)
        weights = np.asarray(wrench["integration_weights_m"], dtype=float)
        if positions.shape[0]:
            if (positions.ndim != 2 or positions.shape[1] != 3
                    or distributed.shape != positions.shape
                    or weights.shape != (positions.shape[0],)
                    or not np.isfinite(positions).all()
                    or not np.isfinite(distributed).all()
                    or not np.isfinite(weights).all()):
                raise ArithmeticError(f"invalid raw quadrature arrays for member {member.id}.")
            raw_weighted_forces = distributed * weights[:, None]
            raw_force = np.sum(raw_weighted_forces, axis=0)
            raw_moment = np.sum(np.cross(positions, raw_weighted_forces), axis=0)
            sampled_force += raw_force
            sampled_moment += raw_moment
            projected = consistent_beam_load_vector_3d(
                start, end, positions, distributed, weights,
            )
            element_vector = np.asarray(projected["global_load_vector"], dtype=float)
            force_residual = float(np.linalg.norm(projected["force_equilibrium_residual_N"]))
            moment_residual = float(np.linalg.norm(projected["moment_equilibrium_residual_Nm"]))
            force_scale_member = max(
                float(np.linalg.norm(projected["integrated_force_global_N"])), 1.0
            )
            moment_scale_member = max(
                float(np.linalg.norm(projected["integrated_moment_about_start_global_Nm"])), 1.0
            )
        else:
            element_vector = np.zeros(12, dtype=float)
            force_residual = 0.0
            moment_residual = 0.0
            force_scale_member = 1.0
            moment_scale_member = 1.0

        force_relative_member = force_residual / force_scale_member
        moment_relative_member = moment_residual / moment_scale_member
        member_status = (
            "PASS" if force_relative_member <= 1e-8
            and moment_relative_member <= 1e-8 else "REVIEW_REQUIRED"
        )

        node_loads[member.start] += element_vector[:6]
        node_loads[member.end] += element_vector[6:]
        member_vectors[member.id] = element_vector
        direct_force += np.asarray(wrench["force"], dtype=float)
        direct_moment += np.asarray(wrench["moment"], dtype=float)
        member_rows.append({
            "member_id": member.id,
            "kind": member.kind,
            "submerged_length_m": float(wrench["submerged_length"]),
            "quadrature_count": int(positions.shape[0]),
            "force_equilibrium_residual_N": force_residual,
            "moment_equilibrium_residual_Nm": moment_residual,
            "force_relative_residual": force_relative_member,
            "moment_relative_residual": moment_relative_member,
            "projection_status": member_status,
        })

    assembled_force = np.zeros(3, dtype=float)
    assembled_moment = np.zeros(3, dtype=float)
    for node_id, load in node_loads.items():
        force_at_node = load[:3]
        couple_at_node = load[3:]
        assembled_force += force_at_node
        assembled_moment += couple_at_node + np.cross(node_xyz[node_id], force_at_node)

    # The raw-sample sums are the independent reference for nodal assembly.
    wrench_sample_force_residual = direct_force - sampled_force
    wrench_sample_moment_residual = direct_moment - sampled_moment
    force_residual_vector = assembled_force - sampled_force
    moment_residual_vector = assembled_moment - sampled_moment
    force_scale = max(float(np.linalg.norm(direct_force)), 1.0)
    moment_scale = max(float(np.linalg.norm(direct_moment)), 1.0)
    return {
        "model_class": model.model_class,
        "formulation": "3D_EULER_BERNOULLI_2_NODE_12_DOF",
        "member_count": len(model.members),
        "node_count": len(model.nodes),
        "member_rows": member_rows,
        "member_load_vectors_global": member_vectors,
        "nodal_loads_global": node_loads,
        "direct_distributed_resultant": {
            "force_N": sampled_force,
            "moment_about_global_origin_Nm": sampled_moment,
            "integration_source": "independent_sum_of_raw_morison_quadrature_samples",
        },
        "member_wrench_cross_check": {
            "force_residual_vector_N": wrench_sample_force_residual,
            "moment_residual_vector_Nm": wrench_sample_moment_residual,
            "force_residual_norm_N": float(np.linalg.norm(wrench_sample_force_residual)),
            "moment_residual_norm_Nm": float(np.linalg.norm(wrench_sample_moment_residual)),
            "status": (
                "PASS" if np.linalg.norm(wrench_sample_force_residual) <= 1e-8 * max(float(np.linalg.norm(sampled_force)), 1.0)
                and np.linalg.norm(wrench_sample_moment_residual) <= 1e-8 * max(float(np.linalg.norm(sampled_moment)), 1.0)
                else "REVIEW_REQUIRED"
            ),
        },
        "assembled_nodal_resultant": {
            "force_N": assembled_force,
            "moment_about_global_origin_Nm": assembled_moment,
        },
        "global_equilibrium": {
            "force_residual_vector_N": force_residual_vector,
            "moment_residual_vector_Nm": moment_residual_vector,
            "force_residual_norm_N": float(np.linalg.norm(force_residual_vector)),
            "moment_residual_norm_Nm": float(np.linalg.norm(moment_residual_vector)),
            "force_relative_residual": float(np.linalg.norm(force_residual_vector) / force_scale),
            "moment_relative_residual": float(np.linalg.norm(moment_residual_vector) / moment_scale),
        },
        "load_projection_tolerance_relative": 1e-8,
        "maximum_member_force_relative_residual": max(
            (row["force_relative_residual"] for row in member_rows), default=0.0
        ),
        "maximum_member_moment_relative_residual": max(
            (row["moment_relative_residual"] for row in member_rows), default=0.0
        ),
        "load_projection_status": (
            "PASS" if all(row["projection_status"] == "PASS" for row in member_rows)
            and np.linalg.norm(wrench_sample_force_residual) <= 1e-8 * force_scale
            and np.linalg.norm(wrench_sample_moment_residual) <= 1e-8 * moment_scale
            and np.linalg.norm(force_residual_vector) <= 1e-8 * force_scale
            and np.linalg.norm(moment_residual_vector) <= 1e-8 * moment_scale
            else "REVIEW_REQUIRED"
        ),
        "scope": (
            "Load projection and external nodal load equilibrium only; "
            "no stiffness solution, support reactions, stress, fatigue, "
            "code checks, or project design verification."
        ),
        "wave": {
            "water_depth_m": model.water_depth_m,
            "wave_height_m": wave_height_m,
            "wave_period_s": wave_period_s,
            "wave_number_m_inv": wave_number,
            "phase": phase,
            "time_s": time_s,
            "Cd": cd,
            "Cm": cm,
            "density_kg_m3": rho_kg_m3,
            "current_velocity_m_s": current_velocity_m_s,
            "quadrature_points_requested": quadrature_points,
        },
    }
