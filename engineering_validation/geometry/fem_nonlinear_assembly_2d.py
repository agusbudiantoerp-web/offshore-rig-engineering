"""Global assembly for isolated corotational 2D frame elements.

DOF order per joint: [ux, uy, rz]. This module does not alter the
existing linear FEM solver and does not solve nonlinear equilibrium.
"""
from __future__ import annotations

import numpy as np

from engineering_validation.geometry.fem_nonlinear_element_2d import (
    corotational_frame_internal_force_2d,
    corotational_frame_tangent_2d,
)


def assemble_corotational_frame_2d(joints, members, displacements,
                                   relative_step=1.0e-7):
    """Assemble internal force and numerical tangent for a 2D frame model.

    Each joint requires joint_id, x_m, y_m. Each member requires member_id,
    start_joint, end_joint, elastic_modulus_pa, area_m2, second_moment_m4.
    The global displacement vector uses three DOFs per joint.
    """
    if not isinstance(joints, (list, tuple)) or not joints:
        raise ValueError("joints must be a nonempty list.")
    if not isinstance(members, (list, tuple)) or not members:
        raise ValueError("members must be a nonempty list.")

    joint_ids = [str(j.get("joint_id", "")) for j in joints]
    if any(not jid for jid in joint_ids) or len(set(joint_ids)) != len(joint_ids):
        raise ValueError("Joint IDs must be nonblank and unique.")
    node_index = {jid: i for i, jid in enumerate(joint_ids)}
    coordinates = {}
    for joint in joints:
        jid = str(joint["joint_id"])
        xy = np.asarray([joint["x_m"], joint["y_m"]], dtype=float)
        if xy.shape != (2,) or not np.all(np.isfinite(xy)):
            raise ValueError(f"{jid}: coordinates must be finite.")
        coordinates[jid] = xy

    ndof = 3 * len(joints)
    u = np.asarray(displacements, dtype=float)
    if u.shape != (ndof,) or not np.all(np.isfinite(u)):
        raise ValueError(f"displacements must be a finite vector of length {ndof}.")

    internal = np.zeros(ndof, dtype=float)
    tangent = np.zeros((ndof, ndof), dtype=float)
    seen_members = set()
    member_audit = []

    for member in members:
        mid = str(member.get("member_id", ""))
        if not mid or mid in seen_members:
            raise ValueError("Member IDs must be nonblank and unique.")
        seen_members.add(mid)
        start = str(member.get("start_joint", ""))
        end = str(member.get("end_joint", ""))
        if start not in node_index or end not in node_index or start == end:
            raise ValueError(f"{mid}: invalid joint references.")

        i, j = node_index[start], node_index[end]
        dofs = [3*i, 3*i+1, 3*i+2, 3*j, 3*j+1, 3*j+2]
        x0 = np.vstack((coordinates[start], coordinates[end]))
        ue = u[dofs]
        args = (x0, ue, member["elastic_modulus_pa"],
                member["area_m2"], member["second_moment_m4"])
        force_result = corotational_frame_internal_force_2d(*args)
        tangent_result = corotational_frame_tangent_2d(
            *args, relative_step=relative_step
        )
        fe = force_result["internal_force_N_Nm"]
        ke = tangent_result["tangent_global_N_per_m"]
        internal[dofs] += fe
        tangent[np.ix_(dofs, dofs)] += ke
        member_audit.append({
            "member_id": mid,
            "dofs": dofs,
            "current_length_m": force_result["current_length_m"],
            "axial_force_N": force_result["axial_force_N"],
            "tangent_method": tangent_result["method"],
        })

    return {
        "internal_force_global_N_Nm": internal,
        "tangent_global_N_per_m": tangent,
        "node_index": node_index,
        "dof_count": ndof,
        "member_audit": member_audit,
        "assembly": "COROTATIONAL_2D_FRAME_INTERNAL_FORCE_AND_TANGENT",
        "engineering_status": "REVIEW REQUIRED",
        "limitations": (
            "Assembly only; no external load vector, boundary-condition "
            "handling, Newton-Raphson iteration, load stepping, cutback, "
            "material nonlinearity, or engineering design check."
        ),
    }
