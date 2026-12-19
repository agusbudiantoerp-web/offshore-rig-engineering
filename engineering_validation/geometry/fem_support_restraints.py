"""Explicit 3D joint support presets shared by structure types and FEM UI.

DOF order follows the FEM page: UX, UY, UZ, RX, RY, RZ.
No support condition is inferred from geometry; every joint remains FREE
unless a user explicitly assigns a support type.
"""
from __future__ import annotations

SUPPORT_PRESETS = {
    "FREE": (False, False, False, False, False, False),
    "PINNED": (True, True, True, False, False, False),
    "FIXED": (True, True, True, True, True, True),
    "ROLLER_Z": (False, False, True, False, False, False),
}


def build_support_restraints(joints, support_type_by_joint=None):
    """Return the FEM page restraint rows for explicit per-joint assignments.

    Unknown joint IDs and support types are rejected. Unassigned joints are
    deliberately left free; the caller must review stability before solving.
    """
    if not isinstance(joints, (list, tuple)):
        raise ValueError("joints must be a list or tuple.")
    support_type_by_joint = support_type_by_joint or {}
    if not isinstance(support_type_by_joint, dict):
        raise ValueError("support_type_by_joint must be a mapping.")
    joint_ids = [str(j.get("joint_id", "")) for j in joints]
    if any(not jid for jid in joint_ids) or len(set(joint_ids)) != len(joint_ids):
        raise ValueError("Every joint must have a unique non-empty joint_id.")
    unknown = set(map(str, support_type_by_joint)) - set(joint_ids)
    if unknown:
        raise ValueError("Support assignments reference unknown joints: " + ", ".join(sorted(unknown)))
    rows = []
    dofs = ("UX", "UY", "UZ", "RX", "RY", "RZ")
    for jid in joint_ids:
        support_type = str(support_type_by_joint.get(jid, "FREE")).upper()
        if support_type not in SUPPORT_PRESETS:
            raise ValueError(f"Unsupported support type for {jid}: {support_type}")
        rows.append({"joint_id": jid, **dict(zip(dofs, SUPPORT_PRESETS[support_type]))})
    return rows



def assess_rigid_body_stability(joints, restraints, tolerance=1.0e-10):
    """Check whether restraints suppress all six 3D rigid-body modes."""
    import numpy as np
    if not isinstance(joints, (list, tuple)) or not joints:
        raise ValueError("joints must be a non-empty list or tuple.")
    if not isinstance(restraints, dict):
        raise ValueError("restraints must be a joint-to-six-Boolean mapping.")
    ids = [str(j.get("joint_id", "")) for j in joints]
    if any(not jid for jid in ids) or len(set(ids)) != len(ids):
        raise ValueError("Every joint must have a unique non-empty joint_id.")
    unknown = set(map(str, restraints)) - set(ids)
    if unknown:
        raise ValueError("Restraints reference unknown joints: " + ", ".join(sorted(unknown)))
    rows = []
    for joint in joints:
        jid = str(joint["joint_id"])
        xyz = np.asarray([joint[k] for k in ("x_m", "y_m", "z_m")], dtype=float)
        if xyz.shape != (3,) or not np.all(np.isfinite(xyz)):
            raise ValueError(f"{jid}: coordinates must be three finite values.")
        flags = restraints.get(jid, (False,) * 6)
        if len(flags) != 6 or any(not isinstance(v, (bool, np.bool_)) for v in flags):
            raise ValueError(f"{jid}: restraints must contain six Boolean DOFs.")
        x, y, z = xyz
        rigid_map = np.array([
            [1., 0., 0., 0., z, -y], [0., 1., 0., -z, 0., x],
            [0., 0., 1., y, -x, 0.], [0., 0., 0., 1., 0., 0.],
            [0., 0., 0., 0., 1., 0.], [0., 0., 0., 0., 0., 1.],
        ])
        for dof, restrained in enumerate(flags):
            if restrained:
                rows.append(rigid_map[dof])
    matrix = np.asarray(rows, dtype=float).reshape((-1, 6)) if rows else np.zeros((0, 6))
    rank = int(np.linalg.matrix_rank(matrix, tol=float(tolerance)))
    return {"rigid_body_constraint_rank": rank, "rigid_body_modes_remaining": 6-rank,
            "kinematically_restrained": rank == 6,
            "diagnostic": "RIGID_BODY_RESTRAINT_RANK_ONLY",
            "engineering_status": "REVIEW REQUIRED"}
