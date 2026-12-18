"""Resolution-sensitivity study for ideal tubular saddle solids.

This is a numerical mesh-convergence gate only. It does not qualify
fabrication geometry or structural connection capacity.
"""
from __future__ import annotations

import math

from engineering_validation.geometry.tubular_joint_geometry import build_tubular_joint_geometry


def build_tubular_joint_mesh_convergence(
    joints, members, profiles, joint_id, *,
    resolutions=(48, 72, 96, 128),
    samples=720,
    volume_tolerance=0.01,
    area_tolerance=0.02,
    chord_member_id=None,
    joint_end_offsets_m=None,
):
    """Compare saddle-only Boolean solids at increasing circumferential meshes.

    Relative changes are measured against the immediately preceding resolution.
    A PASS requires the final two resolutions to satisfy both tolerances,
    every solid to remain watertight/winding-consistent, and independent
    saddle checks to pass. Earlier coarse transitions are reported, not hidden.
    """
    if not isinstance(resolutions, (tuple, list)) or len(resolutions) < 2:
        raise ValueError("At least two circumferential resolutions are required.")
    if any(isinstance(n, bool) or not isinstance(n, int) or n < 32 for n in resolutions):
        raise ValueError("Each circumferential resolution must be an integer >= 32.")
    if tuple(sorted(set(resolutions))) != tuple(resolutions):
        raise ValueError("Resolutions must be unique and strictly increasing.")
    for name, value in (("volume_tolerance", volume_tolerance), ("area_tolerance", area_tolerance)):
        if isinstance(value, bool) or not math.isfinite(float(value)) or float(value) <= 0:
            raise ValueError(f"{name} must be finite and positive.")

    runs = []
    previous = None
    all_topology_valid = True
    all_saddle_checks_pass = True
    for resolution in resolutions:
        result = build_tubular_joint_geometry(
            joints, members, profiles, joint_id,
            samples=samples, build_solids=True,
            chord_member_id=chord_member_id,
            circumferential_sections=resolution,
            joint_end_offsets_m=joint_end_offsets_m,
        )
        solids = {}
        for row in result["solid_geometry"]["member_solids"]:
            member_id = row["member_id"]
            volume = float(row["volume_m3"])
            area = float(row["surface_area_m2"])
            valid = bool(row["is_watertight"] and row["is_winding_consistent"]
                         and math.isfinite(volume) and volume > 0
                         and math.isfinite(area) and area > 0)
            solids[member_id] = {"volume_m3": volume, "surface_area_m2": area,
                                 "topology_valid": valid}
            all_topology_valid = all_topology_valid and valid
        checks = result["solid_geometry"]["independent_saddle_checks"]
        saddle_ok = all(x.get("validation_status") == "PASS" for x in checks)
        all_saddle_checks_pass = all_saddle_checks_pass and saddle_ok
        comparison = {}
        if previous is not None:
            for member_id, current in solids.items():
                prior = previous["solids"].get(member_id)
                if prior is None:
                    raise ValueError(f"Member set changed between resolutions: {member_id}.")
                comparison[member_id] = {
                    "relative_volume_change": abs(current["volume_m3"] - prior["volume_m3"])
                        / max(abs(current["volume_m3"]), abs(prior["volume_m3"])),
                    "relative_surface_area_change": abs(current["surface_area_m2"] - prior["surface_area_m2"])
                        / max(abs(current["surface_area_m2"]), abs(prior["surface_area_m2"])),
                }
        runs.append({
            "circumferential_sections": resolution,
            "members": solids,
            "successive_resolution_comparison": comparison,
            "independent_saddle_checks_pass": saddle_ok,
        })
        previous = {"solids": solids}

    final_comparison = runs[-1]["successive_resolution_comparison"]
    final_pair_converged = bool(final_comparison) and all(
        x["relative_volume_change"] <= float(volume_tolerance)
        and x["relative_surface_area_change"] <= float(area_tolerance)
        for x in final_comparison.values()
    )
    passed = all_topology_valid and all_saddle_checks_pass and final_pair_converged
    return {
        "joint_id": str(joint_id),
        "joint_end_offsets_m": dict(joint_end_offsets_m or {}),
        "eccentric_or_offset_joint": any(
            math.sqrt(sum(float(v) ** 2 for v in offset)) > 0.0
            for offset in (joint_end_offsets_m or {}).values()
        ),
        "method": "SADDLE-ONLY BOOLEAN MESH RESOLUTION SENSITIVITY",
        "resolutions": list(resolutions),
        "volume_relative_tolerance": float(volume_tolerance),
        "surface_area_relative_tolerance": float(area_tolerance),
        "runs": runs,
        "topology_valid_all_resolutions": all_topology_valid,
        "independent_saddle_checks_pass_all_resolutions": all_saddle_checks_pass,
        "final_resolution_pair_converged": final_pair_converged,
        "mesh_convergence_status": "PASS — NUMERICAL GEOMETRY GATE ONLY" if passed else "REVIEW REQUIRED",
        "design_status": "REVIEW REQUIRED",
        "fabrication_release_eligible": False,
        "limitations": [
            "Resolution convergence does not prove physical accuracy or fabrication suitability.",
            "Only ideal straight circular cylinders and saddle-only trimming are covered.",
            "No bevel, cope allowance, root gap, cut length, weld quantity or structural capacity is assessed.",
            "Thresholds are numerical study criteria and require engineering approval for project use.",
        ],
    }
