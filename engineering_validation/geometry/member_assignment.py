"""Member section, material, local-axis orientation and end-connection assignments.

This module records engineering inputs for downstream FEM/connection workflows.
It does not calculate member or connection resistance.
"""
from __future__ import annotations

import math
import copy
from typing import Any

MATERIALS = {
    "S275": {"fy_mpa": 275.0, "fu_mpa": 430.0, "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0},
    "S355": {"fy_mpa": 355.0, "fu_mpa": 470.0, "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0},
    "S460": {"fy_mpa": 460.0, "fu_mpa": 540.0, "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0},
    "ASTM A36": {"fy_mpa": 250.0, "fu_mpa": 400.0, "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0},
    "ASTM A572 Gr.50": {"fy_mpa": 345.0, "fu_mpa": 450.0, "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0},
}

def default_profile_catalog() -> list[dict[str, Any]]:
    return [
        {"profile_id": "CHS_1200x40", "section_shape": "PIPE", "outer_diameter_m": 1.2,
         "section_width_m": None, "section_depth_m": None, "wall_thickness_m": 0.04, "material_grade": "S355", **MATERIALS["S355"]},
        {"profile_id": "RHS_600x400x25", "section_shape": "BOX", "outer_diameter_m": None,
         "section_width_m": 0.6, "section_depth_m": 0.4, "wall_thickness_m": 0.025, "material_grade": "S355", **MATERIALS["S355"]},
    ]

def _finite_positive(value: Any) -> bool:
    try:
        return math.isfinite(float(value)) and float(value) > 0
    except (TypeError, ValueError, OverflowError):
        return False

def validate_profile_catalog(profiles: list[dict]) -> dict:
    issues: list[str] = []
    ids = [str(p.get("profile_id", "")).strip() for p in profiles]
    if any(not x for x in ids):
        issues.append("Profile ID cannot be blank.")
    if len(ids) != len(set(ids)):
        issues.append("Profile IDs must be unique.")
    for p in profiles:
        pid = str(p.get("profile_id", "")).strip() or "<blank>"
        shape = str(p.get("section_shape", "")).upper()
        wall = p.get("wall_thickness_m")
        if not _finite_positive(wall):
            issues.append(f"{pid}: wall thickness must be finite and positive.")
            continue
        t = float(wall)
        if shape == "PIPE":
            d = p.get("outer_diameter_m")
            if not _finite_positive(d) or 2*t >= float(d):
                issues.append(f"{pid}: require PIPE OD > 2 × wall thickness.")
        elif shape in ("BOX", "RHS", "SHS"):
            b, h = p.get("section_width_m"), p.get("section_depth_m")
            if not _finite_positive(b) or not _finite_positive(h) or 2*t >= min(float(b), float(h)):
                issues.append(f"{pid}: require BOX/RHS/SHS width and depth > 2 × wall thickness.")
        else:
            issues.append(f"{pid}: unsupported section shape {shape!r}.")
        for field in ("fy_mpa", "fu_mpa", "elastic_modulus_mpa", "density_kg_m3"):
            if p.get(field) is not None and not _finite_positive(p.get(field)):
                issues.append(f"{pid}: {field} must be finite and positive.")
    return {"valid": not issues and bool(profiles), "issues": issues, "profile_count": len(profiles)}

def apply_member_assignments(members: list[dict], profiles: list[dict],
                             material_overrides: dict[str, dict] | None = None) -> list[dict]:
    """Return enriched member records without mutating caller-owned inputs."""
    catalog = {str(p["profile_id"]): copy.deepcopy(p) for p in profiles if str(p.get("profile_id", "")).strip()}
    overrides = material_overrides or {}
    result = []
    for source in members:
        row = copy.deepcopy(source)
        pid = str(row.get("profile_id", "")).strip()
        requested_grade = row.get("material_grade") or row.get("material")
        profile = {}
        if pid:
            if pid not in catalog:
                raise ValueError(f"Member {row.get('member_id')}: unknown profile_id {pid}.")
            profile = catalog[pid]
            row.update({k: v for k, v in profile.items() if k != "profile_id"})
            row["profile_id"] = pid
        grade = str(requested_grade or profile.get("material_grade") or "S355")
        if grade in MATERIALS:
            props = dict(MATERIALS[grade])
        else:
            props = {}
            for field in ("fy_mpa", "fu_mpa", "elastic_modulus_mpa", "density_kg_m3"):
                if profile.get(field) is not None:
                    props[field] = profile[field]
        props.update(overrides.get(str(row.get("member_id")), {}))
        row["material_grade"] = grade
        row["material_properties"] = props
        row.setdefault("local_y_reference", "GLOBAL_Z")
        row.setdefault("section_roll_deg", 0.0)
        row.setdefault("start_connection_type", "WELDED")
        row.setdefault("end_connection_type", "WELDED")
        if not str(row.get("start_connection_id", "")).strip():
            row["start_connection_id"] = f'CONN_{row.get("start_joint", "START")}'
        if not str(row.get("end_connection_id", "")).strip():
            row["end_connection_id"] = f'CONN_{row.get("end_joint", "END")}'
        row.setdefault("start_bolt_count", 4)
        row.setdefault("start_bolt_diameter_mm", 20.0)
        row.setdefault("start_weld_leg_mm", 8.0)
        row.setdefault("end_bolt_count", 4)
        row.setdefault("end_bolt_diameter_mm", 20.0)
        row.setdefault("end_weld_leg_mm", 8.0)
        result.append(row)
    return result

def validate_member_assignments(members: list[dict], profiles: list[dict]) -> dict:
    issues: list[str] = []
    catalog_result = validate_profile_catalog(profiles)
    issues.extend(catalog_result["issues"])
    catalog = {str(p.get("profile_id", "")): p for p in profiles}
    member_ids = [str(m.get("member_id", "")).strip() for m in members]
    if len(member_ids) != len(set(member_ids)):
        issues.append("Member IDs must be unique before assignments are published.")
    for m in members:
        mid = str(m.get("member_id", "")).strip() or "<blank>"
        pid = str(m.get("profile_id", "")).strip()
        if pid not in catalog:
            issues.append(f"{mid}: select an existing profile_id.")
        grade = str(m.get("material_grade") or catalog.get(pid, {}).get("material_grade", "S355"))
        if grade not in MATERIALS and grade != "Other / user-defined":
            issues.append(f"{mid}: unsupported material grade {grade!r}.")
        if grade == "Other / user-defined" and pid in catalog:
            for field in ("fy_mpa", "fu_mpa", "elastic_modulus_mpa", "density_kg_m3"):
                if not _finite_positive(catalog[pid].get(field)):
                    issues.append(f"{mid}: custom material requires positive {field} in the profile library.")
        try:
            roll = float(m.get("section_roll_deg", 0.0))
            if not math.isfinite(roll):
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            issues.append(f"{mid}: section roll angle must be finite.")
        if str(m.get("local_y_reference", "GLOBAL_Z")) not in ("GLOBAL_Z", "GLOBAL_Y", "GLOBAL_X"):
            issues.append(f"{mid}: invalid local-y reference axis.")
        for end in ("start", "end"):
            if not str(m.get(f"{end}_connection_id", "")).strip():
                issues.append(f"{mid}: {end} connection ID cannot be blank.")
            kind = str(m.get(f"{end}_connection_type", "NONE")).upper()
            if kind not in ("NONE", "BOLTED", "WELDED"):
                issues.append(f"{mid}: {end} connection must be NONE, BOLTED or WELDED.")
            if kind == "BOLTED":
                if not _finite_positive(m.get(f"{end}_bolt_count")) or int(float(m[f"{end}_bolt_count"])) != float(m[f"{end}_bolt_count"]):
                    issues.append(f"{mid}: {end} bolt count must be a positive integer.")
                if not _finite_positive(m.get(f"{end}_bolt_diameter_mm")):
                    issues.append(f"{mid}: {end} bolt diameter must be positive.")
            if kind == "WELDED" and not _finite_positive(m.get(f"{end}_weld_leg_mm")):
                issues.append(f"{mid}: {end} weld leg must be positive.")
    return {"valid": not issues and bool(members), "issues": issues,
            "member_count": len(members), "profile_count": len(profiles),
            "scope": "Assignment/input validation only; no member FEM or connection capacity checks."}


def update_member_assignment(members: list[dict], member_id: str,
                             updates: dict[str, Any]) -> list[dict]:
    """Update assignment fields on exactly one member; preserve every other row."""
    allowed = {
        "profile_id", "material_grade", "section_roll_deg", "local_y_reference",
        "start_connection_type", "end_connection_type",
        "start_connection_id", "end_connection_id",
        "start_bolt_count", "start_bolt_diameter_mm", "start_weld_leg_mm",
        "end_bolt_count", "end_bolt_diameter_mm", "end_weld_leg_mm",
    }
    unknown = sorted(set(updates) - allowed)
    if unknown:
        raise ValueError(f"Unsupported member assignment fields: {', '.join(unknown)}.")
    rows = copy.deepcopy(members)
    matches = [i for i, row in enumerate(rows) if str(row.get("member_id")) == str(member_id)]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one member with ID {member_id!r}; found {len(matches)}.")
    rows[matches[0]].update(updates)
    return rows


def infer_local_y_reference(start_xyz, end_xyz) -> str:
    """Choose the global axis least parallel to a member's local x-axis."""
    try:
        delta = [float(b) - float(a) for a, b in zip(start_xyz, end_xyz)]
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Member end coordinates must be finite 3-vectors.") from exc
    if len(delta) != 3 or not all(math.isfinite(v) for v in delta):
        raise ValueError("Member end coordinates must be finite 3-vectors.")
    length = math.sqrt(sum(v * v for v in delta))
    if length <= 1e-12:
        raise ValueError("Cannot infer local axes for a zero-length member.")
    direction = [v / length for v in delta]
    axes = {"GLOBAL_X": (1.0, 0.0, 0.0), "GLOBAL_Y": (0.0, 1.0, 0.0),
            "GLOBAL_Z": (0.0, 0.0, 1.0)}
    return min(axes, key=lambda name: abs(sum(a * b for a, b in zip(direction, axes[name]))))
