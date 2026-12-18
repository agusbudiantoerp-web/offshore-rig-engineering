"""Global assembly of preliminary 3D frame geometric stiffness.

This module deliberately consumes the existing first-order FEM assembly
metadata and does not modify the linear solver. Axial member forces must be
provided explicitly (tension positive, compression negative).
"""
from __future__ import annotations

import math
import numpy as np

from engineering_validation.geometry.fem_geometric_stiffness import (
    frame_element_geometric_stiffness_3d,
    transform_frame_geometric_stiffness_3d,
)


def assemble_global_geometric_stiffness(
    elastic_assembly: dict,
    axial_forces_N: dict[str, float],
) -> dict:
    """Assemble member geometric matrices into the existing global DOF space.

    Args:
        elastic_assembly: Result from fem_frame.assemble_global_stiffness.
        axial_forces_N: Exact member_id -> signed axial force mapping.
            Tension is positive; compression is negative. Every assembled
            member must have an explicit value, including zero.

    Returns:
        K_geometric_global_N_per_m, K_tangent_global_N_per_m, and audit
        metadata. This is a linearized tangent contribution only; it does
        not calculate updated axial forces or solve nonlinear equilibrium.
    """
    if not isinstance(elastic_assembly, dict):
        raise ValueError("elastic_assembly must be the FEM assembly mapping.")
    try:
        elastic = np.asarray(elastic_assembly["K_global_N_per_m"], dtype=float)
        dof_count = int(elastic_assembly["dof_count"])
        elements = elastic_assembly["element_data"]
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("elastic_assembly is missing valid global FEM data.") from exc
    if dof_count <= 0 or elastic.shape != (dof_count, dof_count):
        raise ValueError("Elastic global stiffness shape does not match dof_count.")
    if not np.all(np.isfinite(elastic)):
        raise ValueError("Elastic global stiffness must be finite.")
    if not isinstance(elements, (list, tuple)) or not elements:
        raise ValueError("Elastic assembly must contain element_data.")
    if not isinstance(axial_forces_N, dict):
        raise ValueError("axial_forces_N must map member IDs to signed forces.")

    member_ids = [str(item.get("member_id", "")) for item in elements]
    if any(not member_id for member_id in member_ids) or len(set(member_ids)) != len(member_ids):
        raise ValueError("Element member IDs must be nonblank and unique.")
    if set(axial_forces_N) != set(member_ids):
        missing = sorted(set(member_ids) - set(axial_forces_N))
        extra = sorted(set(axial_forces_N) - set(member_ids))
        raise ValueError(f"Axial force keys must match members; missing={missing}, extra={extra}.")

    geometric = np.zeros((dof_count, dof_count), dtype=float)
    audit = []
    for element in elements:
        member_id = str(element["member_id"])
        try:
            length = float(element["length_m"])
            axial = float(axial_forces_N[member_id])
            dofs = np.asarray(element["dofs"], dtype=int)
            rotation = np.asarray(element["rotation_local_from_global"], dtype=float)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{member_id}: invalid geometric assembly metadata.") from exc
        if not math.isfinite(length) or length <= 0.0 or not math.isfinite(axial):
            raise ValueError(f"{member_id}: length and axial force must be finite; length positive.")
        if dofs.shape != (12,) or np.any(dofs < 0) or np.any(dofs >= dof_count):
            raise ValueError(f"{member_id}: element DOF map must contain 12 valid global indices.")
        if len(set(dofs.tolist())) != 12:
            raise ValueError(f"{member_id}: element DOF indices must be unique.")
        local = frame_element_geometric_stiffness_3d(length, axial)
        global_element = transform_frame_geometric_stiffness_3d(local, rotation)
        geometric[np.ix_(dofs, dofs)] += global_element
        audit.append({
            "member_id": member_id,
            "length_m": length,
            "axial_force_N": axial,
            "axial_force_sign": "TENSION" if axial > 0.0 else (
                "COMPRESSION" if axial < 0.0 else "ZERO"
            ),
            "local_geometric_stiffness_N_per_m": local,
            "global_geometric_stiffness_N_per_m": global_element,
            "global_dofs": dofs.tolist(),
        })

    if not np.allclose(geometric, geometric.T, rtol=1e-11, atol=1e-9):
        raise ValueError("Assembled global geometric stiffness is not symmetric.")
    tangent = elastic + geometric
    return {
        "K_geometric_global_N_per_m": geometric,
        "K_tangent_global_N_per_m": tangent,
        "K_elastic_global_N_per_m": elastic.copy(),
        "dof_count": dof_count,
        "member_count": len(audit),
        "member_axial_force_audit": audit,
        "assembly": "DIRECT_STIFFNESS_3D_GEOMETRIC_TANGENT",
        "axial_force_convention": "TENSION_POSITIVE_COMPRESSION_NEGATIVE",
        "equilibrium_iteration_performed": False,
        "engineering_status": "REVIEW REQUIRED",
        "limitations": (
            "Linearized geometric stiffness assembly only. Axial forces are "
            "externally supplied and are not recovered or updated from the "
            "displacement state. No nonlinear residual, load stepping, "
            "imperfections, residual stress, or convergence iteration is solved."
        ),
    }
