"""Assembly breakdown and preliminary geometric BOQ from canonical jacket geometry.

This module deliberately separates model-derived quantities from fabrication details.
Lengths are node-to-node centreline lengths; masses are section-area estimates.
It does not infer weld prep, bevels, root gaps, cope cuts, or connection allowances.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

STEEL_DENSITY_KG_M3 = 7850.0


def _finite_positive(value: Any, label: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite positive number.") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be a finite positive number.")
    return number


def _profile_for(member: dict, profile_catalog: list[dict]) -> dict:
    profile_id = member.get("profile_id")
    if profile_id and not profile_catalog:
        # Unit/legacy models may carry complete section dimensions on each member.
        return dict(member)
    if profile_id:
        matches = [p for p in profile_catalog if str(p.get("profile_id")) == str(profile_id)]
        if len(matches) != 1:
            raise ValueError(f"Member {member.get('member_id')} references missing or duplicate profile {profile_id}.")
        profile = dict(matches[0])
        # Geometry stored on the member remains the fallback for legacy records.
        for key in ("section_shape", "outer_diameter_m", "section_width_m", "section_depth_m", "wall_thickness_m", "material_grade", "material"):
            if profile.get(key) is None and member.get(key) is not None:
                profile[key] = member[key]
        return profile
    return dict(member)


def section_area_m2(profile: dict) -> float:
    """Return nominal steel area using sharp-corner BOX approximation."""
    shape = str(profile.get("section_shape", "")).upper()
    t = _finite_positive(profile.get("wall_thickness_m"), "Wall thickness")
    if shape == "PIPE":
        od = _finite_positive(profile.get("outer_diameter_m"), "PIPE outside diameter")
        if od <= 2.0 * t:
            raise ValueError("PIPE outside diameter must exceed twice the wall thickness.")
        return math.pi / 4.0 * (od * od - (od - 2.0 * t) ** 2)
    if shape in ("BOX", "RHS", "SHS"):
        width = _finite_positive(profile.get("section_width_m"), "BOX width")
        depth = _finite_positive(profile.get("section_depth_m"), "BOX depth")
        if width <= 2.0 * t or depth <= 2.0 * t:
            raise ValueError("BOX outer dimensions must exceed twice the wall thickness.")
        return width * depth - (width - 2.0 * t) * (depth - 2.0 * t)
    raise ValueError(f"Unsupported BOQ section shape: {shape!r}.")


def _member_length(member: dict, joint_map: dict[str, dict]) -> float:
    mid = str(member.get("member_id", ""))
    start_id, end_id = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
    if start_id not in joint_map or end_id not in joint_map:
        raise ValueError(f"Member {mid} references an unknown endpoint.")
    a, b = joint_map[start_id], joint_map[end_id]
    coords_a = [float(a[k]) for k in ("x_m", "y_m", "z_m")]
    coords_b = [float(b[k]) for k in ("x_m", "y_m", "z_m")]
    if not all(math.isfinite(v) for v in coords_a + coords_b):
        raise ValueError(f"Member {mid} has non-finite endpoint coordinates.")
    length = math.dist(coords_a, coords_b)
    if not math.isfinite(length) or length <= 1e-12:
        raise ValueError(f"Member {mid} has zero or invalid centreline length.")
    return length


def build_assembly_breakdown(
    joints: list[dict],
    members: list[dict],
    assemblies: list[dict],
    assignments: dict[str, str],
) -> dict:
    """Validate user-defined subassemblies and return assigned/unassigned members.

    Each assembly is {assembly_id, name, sequence?}; assignments maps member_id
    to assembly_id. Every source member remains referenced by its original ID.
    """
    joint_ids = [str(j.get("joint_id", "")) for j in joints]
    member_ids = [str(m.get("member_id", "")) for m in members]
    assembly_ids = [str(a.get("assembly_id", "")) for a in assemblies]
    for label, values in (("joint", joint_ids), ("member", member_ids), ("assembly", assembly_ids)):
        if any(not value for value in values) or len(values) != len(set(values)):
            raise ValueError(f"{label.capitalize()} IDs must be non-empty and unique.")
    joint_set, member_set, assembly_set = set(joint_ids), set(member_ids), set(assembly_ids)
    if any(str(m.get("start_joint")) not in joint_set or str(m.get("end_joint")) not in joint_set for m in members):
        raise ValueError("Every source member must reference existing joints.")
    if any(not str(a.get("name", "")).strip() for a in assemblies):
        raise ValueError("Every assembly requires a non-empty name.")
    unknown_members = sorted(set(map(str, assignments)) - member_set)
    unknown_assemblies = sorted(set(map(str, assignments.values())) - assembly_set)
    if unknown_members:
        raise ValueError("Assignments contain unknown members: " + ", ".join(unknown_members))
    if unknown_assemblies:
        raise ValueError("Assignments contain unknown assemblies: " + ", ".join(unknown_assemblies))

    grouped = {aid: [] for aid in assembly_ids}
    for member_id, assembly_id in assignments.items():
        grouped[str(assembly_id)].append(str(member_id))
    rows = []
    for assembly in assemblies:
        aid = str(assembly["assembly_id"])
        rows.append({
            "assembly_id": aid,
            "name": str(assembly["name"]).strip(),
            "sequence": int(assembly.get("sequence", 0)),
            "member_ids": sorted(grouped[aid]),
            "member_count": len(grouped[aid]),
        })
    assigned = set(map(str, assignments))
    joint_assembly_members = defaultdict(lambda: {"assembly_ids": set(), "member_ids": set()})
    for member in members:
        mid = str(member["member_id"])
        aid = assignments.get(mid)
        if not aid:
            continue
        for jid in (str(member["start_joint"]), str(member["end_joint"])):
            joint_assembly_members[jid]["assembly_ids"].add(str(aid))
            joint_assembly_members[jid]["member_ids"].add(mid)
    interface_joints = [
        {
            "joint_id": jid,
            "assembly_ids": sorted(data["assembly_ids"]),
            "member_ids": sorted(data["member_ids"]),
        }
        for jid, data in sorted(joint_assembly_members.items())
        if len(data["assembly_ids"]) > 1
    ]
    return {
        "assemblies": rows,
        "unassigned_member_ids": sorted(member_set - assigned),
        "interface_joints": interface_joints,
        "source_member_count": len(members),
        "assigned_member_count": len(assigned),
        "status": "REVIEW REQUIRED",
    }


def generate_preliminary_boq(
    joints: list[dict],
    members: list[dict],
    assemblies: list[dict],
    assignments: dict[str, str],
    profile_catalog: list[dict] | None = None,
) -> dict:
    """Create member cut schedule and grouped preliminary BOQ.

    The reported cut length is centreline geometry, not a fabrication cut length.
    """
    breakdown = build_assembly_breakdown(joints, members, assemblies, assignments)
    joint_map = {str(j["joint_id"]): j for j in joints}
    assembly_map = {str(a["assembly_id"]): a for a in assemblies}
    catalog = profile_catalog or []
    detail_rows = []
    grouped = defaultdict(lambda: {"quantity": 0, "total_length_m": 0.0, "total_mass_kg": 0.0})
    for member in members:
        mid = str(member["member_id"])
        aid = assignments.get(mid)
        length = _member_length(member, joint_map)
        profile = _profile_for(member, catalog)
        area = section_area_m2(profile)
        density = _finite_positive(profile.get("density_kg_m3", STEEL_DENSITY_KG_M3), "Material density")
        mass = area * length * density
        shape = str(profile.get("section_shape", "")).upper()
        material = str(profile.get("material_grade", profile.get("material", "UNSPECIFIED")))
        dims = (
            ("OD", round(float(profile["outer_diameter_m"]), 6), "t", round(float(profile["wall_thickness_m"]), 6))
            if shape == "PIPE" else
            ("B", round(float(profile["section_width_m"]), 6), "H", round(float(profile["section_depth_m"]), 6), "t", round(float(profile["wall_thickness_m"]), 6))
        )
        profile_id = str(member.get("profile_id") or profile.get("profile_id") or "UNASSIGNED_PROFILE")
        key = (aid or "UNASSIGNED", profile_id, shape, material, dims)
        item = grouped[key]
        item["quantity"] += 1
        item["total_length_m"] += length
        item["total_mass_kg"] += mass
        detail_rows.append({
            "assembly_id": aid or "UNASSIGNED",
            "assembly_name": str(assembly_map[aid]["name"]) if aid else "UNASSIGNED",
            "member_id": mid,
            "member_type": str(member.get("member_type", "UNSPECIFIED")),
            "profile_id": profile_id,
            "section_shape": shape,
            "material": material,
            "centreline_length_m": length,
            "estimated_mass_kg": mass,
            "quantity": 1,
            "quantity_basis": "ONE SOURCE MEMBER",
        })
    boq_rows = []
    for (aid, profile_id, shape, material, dims), values in sorted(grouped.items(), key=lambda item: tuple(map(str, item[0]))):
        boq_rows.append({
            "assembly_id": aid,
            "profile_id": profile_id,
            "section_shape": shape,
            "material": material,
            "section_dimensions": dims,
            "quantity": values["quantity"],
            "total_centreline_length_m": values["total_length_m"],
            "estimated_mass_kg": values["total_mass_kg"],
            "quantity_basis": "MODEL GEOMETRY · PRELIMINARY",
        })
    return {
        "assembly_breakdown": breakdown,
        "member_schedule": detail_rows,
        "boq": boq_rows,
        "totals": {
            "member_count": len(detail_rows),
            "assigned_member_count": breakdown["assigned_member_count"],
            "unassigned_member_count": len(breakdown["unassigned_member_ids"]),
            "total_centreline_length_m": sum(r["centreline_length_m"] for r in detail_rows),
            "estimated_total_mass_kg": sum(r["estimated_mass_kg"] for r in detail_rows),
        },
        "limitations": [
            "Centreline length is not a fabrication cut length.",
            "Sharp-corner BOX area is a nominal approximation; corner radii and mill tolerances are excluded.",
            "No bevel, cope, saddle, root gap, weld volume, weld consumable, coating, wastage, or procurement stock allowance is calculated.",
            "Connection and fabrication geometry require separate verified detailing before IFC release.",
        ],
        "status": "REVIEW REQUIRED",
    }


def suggest_assemblies_by_elevation_and_type(
    joints: list[dict],
    members: list[dict],
    elevation_bands: int = 1,
) -> dict:
    """Suggest deterministic groups by member type and midpoint elevation.

    This is a reviewable starting point, not a fabrication/transport optimizer.
    Every member is assigned exactly once; manual editing remains authoritative.
    """
    if isinstance(elevation_bands, bool) or not isinstance(elevation_bands, int) or elevation_bands < 1 or elevation_bands > 100:
        raise ValueError("Elevation band count must be an integer from 1 to 100.")
    joint_map = {str(j.get("joint_id", "")): j for j in joints}
    if len(joint_map) != len(joints) or "" in joint_map:
        raise ValueError("Joint IDs must be non-empty and unique.")
    if not members:
        return {"assemblies": [], "assignments": {}, "status": "REVIEW REQUIRED"}
    mid_elevations = {}
    for member in members:
        mid = str(member.get("member_id", ""))
        if not mid:
            raise ValueError("Member IDs must be non-empty.")
        start_id, end_id = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
        if start_id not in joint_map or end_id not in joint_map:
            raise ValueError(f"Member {mid} references an unknown endpoint.")
        z0, z1 = float(joint_map[start_id]["z_m"]), float(joint_map[end_id]["z_m"])
        if not math.isfinite(z0) or not math.isfinite(z1):
            raise ValueError(f"Member {mid} has non-finite elevation.")
        mid_elevations[mid] = (z0 + z1) / 2.0
    if len(mid_elevations) != len(members):
        raise ValueError("Member IDs must be unique.")
    z_min, z_max = min(mid_elevations.values()), max(mid_elevations.values())
    span = z_max - z_min
    grouped = defaultdict(list)
    for member in members:
        mid = str(member["member_id"])
        elevation = mid_elevations[mid]
        band = 0 if span <= 1e-12 else min(
            elevation_bands - 1,
            int((elevation - z_min) / span * elevation_bands),
        )
        raw_type = str(member.get("member_type") or "MEMBER").strip().upper()
        safe_type = "".join(ch if ch.isalnum() else "-" for ch in raw_type).strip("-") or "MEMBER"
        grouped[(band, safe_type)].append(mid)
    assemblies, assignments = [], {}
    for sequence, ((band, member_type), member_ids) in enumerate(sorted(grouped.items()), start=1):
        aid = f"AUTO-E{band + 1:02d}-{member_type}"
        assemblies.append({
            "assembly_id": aid,
            "name": f"Elevation band {band + 1} · {member_type}",
            "sequence": sequence * 10,
            "suggested": True,
        })
        for mid in member_ids:
            assignments[mid] = aid
    return {
        "assemblies": assemblies,
        "assignments": assignments,
        "status": "REVIEW REQUIRED",
        "basis": "Member type + midpoint elevation bands; review and manually adjust before fabrication.",
    }
