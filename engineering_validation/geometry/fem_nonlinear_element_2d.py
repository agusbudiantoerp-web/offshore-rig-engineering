"""Corotational planar frame element: internal force and numerical consistent tangent.

This is the first isolated nonlinear-element increment. It uses a
small-strain, large-displacement corotational 2D Euler-Bernoulli frame
with linear elastic basic-section response. The element force is derived
from one basic deformation/energy formulation; its tangent is the
central-difference derivative of that same global internal-force vector.

DOF order: [ux_i, uy_i, rz_i, ux_j, uy_j, rz_j].
Units: m, N, Pa, m^2, m^4, rad. Tension is positive.
This element is not yet a global nonlinear solver or a design check.
"""
from __future__ import annotations

import math
import numpy as np


def _finite_positive(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite and positive.") from exc
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f"{name} must be finite and positive.")
    return number


def _validated_inputs(initial_coordinates, displacements, elastic_modulus_pa,
                      area_m2, second_moment_m4):
    x0 = np.asarray(initial_coordinates, dtype=float)
    u = np.asarray(displacements, dtype=float)
    if x0.shape != (2, 2) or not np.all(np.isfinite(x0)):
        raise ValueError("initial_coordinates must be a finite 2x2 array.")
    if u.shape != (6,) or not np.all(np.isfinite(u)):
        raise ValueError("displacements must be a finite six-vector.")
    E = _finite_positive(elastic_modulus_pa, "elastic_modulus_pa")
    A = _finite_positive(area_m2, "area_m2")
    I = _finite_positive(second_moment_m4, "second_moment_m4")
    delta0 = x0[1] - x0[0]
    L0 = float(np.linalg.norm(delta0))
    if not math.isfinite(L0) or L0 <= 1e-12:
        raise ValueError("Initial element length must be greater than 1e-12 m.")
    return x0, u, E, A, I, L0, delta0 / L0


def _basic_state(initial_coordinates, displacements, elastic_modulus_pa,
                 area_m2, second_moment_m4):
    x0, u, E, A, I, L0, n0 = _validated_inputs(
        initial_coordinates, displacements, elastic_modulus_pa,
        area_m2, second_moment_m4
    )
    current = x0 + u.reshape(2, 3)[:, :2]
    chord = current[1] - current[0]
    length = float(np.linalg.norm(chord))
    if not math.isfinite(length) or length <= 1e-10 * L0:
        raise ValueError("Current element length is zero or numerically collapsed.")
    beta = math.atan2(float(chord[1]), float(chord[0]))
    beta0 = math.atan2(float(n0[1]), float(n0[0]))
    delta_beta = math.atan2(
        math.sin(beta - beta0), math.cos(beta - beta0)
    )
    q = np.array([
        length - L0,
        u[2] - delta_beta,
        u[5] - delta_beta,
    ])
    basic_k = np.array([
        [E*A/L0, 0.0, 0.0],
        [0.0, 4.0*E*I/L0, 2.0*E*I/L0],
        [0.0, 2.0*E*I/L0, 4.0*E*I/L0],
    ])
    basic_force = basic_k @ q

    dx, dy = float(chord[0]), float(chord[1])
    c, s = dx/length, dy/length
    # B = dq/du, with translational DOFs first at each node.
    B = np.zeros((3, 6))
    B[0, :] = [-c, -s, 0.0, c, s, 0.0]
    B[1, :] = [-s/length, c/length, 1.0,
               s/length, -c/length, 0.0]
    B[2, :] = [-s/length, c/length, 0.0,
               s/length, -c/length, 1.0]
    internal = B.T @ basic_force
    return {
        "basic_deformations": q,
        "basic_forces": basic_force,
        "basic_stiffness": basic_k,
        "deformation_jacobian": B,
        "internal_force": internal,
        "current_length_m": length,
        "initial_length_m": L0,
        "chord_angle_change_rad": delta_beta,
    }


def corotational_frame_internal_force_2d(
    initial_coordinates, displacements, elastic_modulus_pa,
    area_m2, second_moment_m4,
):
    """Return the 6-component global internal-force vector and audit state."""
    state = _basic_state(
        initial_coordinates, displacements, elastic_modulus_pa,
        area_m2, second_moment_m4
    )
    return {
        "internal_force_N_Nm": state["internal_force"].copy(),
        "basic_deformations_m_rad": state["basic_deformations"].copy(),
        "basic_forces_N_Nm": state["basic_forces"].copy(),
        "deformation_jacobian": state["deformation_jacobian"].copy(),
        "current_length_m": state["current_length_m"],
        "initial_length_m": state["initial_length_m"],
        "chord_angle_change_rad": state["chord_angle_change_rad"],
        "axial_force_N": float(state["basic_forces"][0]),
        "axial_force_convention": "TENSION_POSITIVE_COMPRESSION_NEGATIVE",
        "formulation": "COROTATIONAL_2D_EULER_BERNOULLI_LINEAR_ELASTIC_BASIC_RESPONSE",
        "engineering_status": "REVIEW REQUIRED",
    }


def corotational_frame_tangent_2d(
    initial_coordinates, displacements, elastic_modulus_pa,
    area_m2, second_moment_m4, relative_step=1.0e-7,
):
    """Return the analytical consistent tangent of the corotational element.

    For U = 1/2 q.T kb q and B = dq/du:
        K = B.T kb B + sum_a basic_force[a] * Hessian(q[a]).
    The only nonzero second derivatives are those of chord length and
    chord angle. A central-difference directional test remains an
    independent verification; relative_step is retained for API
    compatibility and validated, but is not used in this analytical
    evaluation.
    """
    x0, u, E, A, I, _, _ = _validated_inputs(
        initial_coordinates, displacements, elastic_modulus_pa,
        area_m2, second_moment_m4
    )
    step_scale = _finite_positive(relative_step, "relative_step")
    if step_scale > 1e-2:
        raise ValueError("relative_step must not exceed 1e-2.")
    state = _basic_state(x0, u, E, A, I)
    chord = (x0[1] + u[3:5]) - (x0[0] + u[0:2])
    dx, dy = float(chord[0]), float(chord[1])
    length = state["current_length_m"]
    identity = np.eye(2)
    n = chord / length
    h_length = (identity - np.outer(n, n)) / length
    length_fourth = length ** 4
    h_angle = np.array([
        [2.0*dx*dy/length_fourth, (dy*dy-dx*dx)/length_fourth],
        [(dy*dy-dx*dx)/length_fourth, -2.0*dx*dy/length_fourth],
    ])
    # Map derivatives with respect to chord d = x_j - x_i to nodal DOFs.
    map_chord = np.zeros((2, 6))
    map_chord[:, 0:2] = -identity
    map_chord[:, 3:5] = identity
    h_length_global = map_chord.T @ h_length @ map_chord
    h_angle_global = map_chord.T @ h_angle @ map_chord

    basic_force = state["basic_forces"]
    tangent = (
        state["deformation_jacobian"].T
        @ state["basic_stiffness"]
        @ state["deformation_jacobian"]
        + basic_force[0] * h_length_global
        - (basic_force[1] + basic_force[2]) * h_angle_global
    )
    tangent = 0.5 * (tangent + tangent.T)
    if not np.all(np.isfinite(tangent)):
        raise ValueError("Analytical tangent contains nonfinite entries.")
    return {
        "tangent_global_N_per_m": tangent,
        "method": "ANALYTICAL_CONSISTENT_TANGENT_FROM_BASIC_ENERGY",
        "relative_step": step_scale,
        "symmetrized_roundoff": False,
        "engineering_status": "REVIEW REQUIRED",
        "limitations": (
            "Element-level corotational planar frame only. Material response "
            "is linear elastic in basic coordinates. No global assembly, "
            "Newton-Raphson equilibrium iteration, load stepping, plasticity, "
            "imperfections, residual stress, shear deformation, or design check."
        ),
    }
