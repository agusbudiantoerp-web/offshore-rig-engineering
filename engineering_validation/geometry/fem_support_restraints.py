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
