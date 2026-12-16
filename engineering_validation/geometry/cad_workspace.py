"""CAD-style manual node/element editing primitives for the canonical jacket model."""
from __future__ import annotations

import math
import copy
from typing import Any


def add_node(joints: list[dict], x_m: float, y_m: float, z_m: float,
             joint_id: str | None = None) -> tuple[list[dict], str]:
    """Add a finite-coordinate node; reject duplicate IDs and coincident nodes."""
    xyz = tuple(float(v) for v in (x_m, y_m, z_m))
    if not all(math.isfinite(v) for v in xyz):
        raise ValueError("Node coordinates X/Y/Z must be finite numbers.")
    rows = [dict(row) for row in joints]
    new_id = (joint_id or f"N_MAN_{len(rows)+1:03d}").strip()
    if not new_id or any(str(row.get("joint_id", "")).strip() == new_id for row in rows):
        raise ValueError(f"Joint ID {new_id!r} is blank or already exists.")
    for row in rows:
        try:
            old = tuple(float(row[k]) for k in ("x_m", "y_m", "z_m"))
            if math.dist(old, xyz) <= 1e-9:
                raise ValueError(f"A node already exists at these coordinates: {row.get('joint_id')}.")
        except (KeyError, TypeError, ValueError):
            raise
    rows.append({"joint_id": new_id, "x_m": xyz[0], "y_m": xyz[1], "z_m": xyz[2]})
    return rows, new_id


def connect_nodes(joints: list[dict], members: list[dict], start_joint: str,
                  end_joint: str, profile: dict, member_id: str | None = None,
                  member_type: str = "MEMBER") -> tuple[list[dict], str]:
    """Connect two existing distinct nodes with a canonical section-bearing member."""
    node_map = {str(row.get("joint_id")): row for row in joints}
    if start_joint == end_joint or start_joint not in node_map or end_joint not in node_map:
        raise ValueError("Select two different existing nodes.")
    a, b = node_map[start_joint], node_map[end_joint]
    length = math.dist(tuple(float(a[k]) for k in ("x_m","y_m","z_m")),
                       tuple(float(b[k]) for k in ("x_m","y_m","z_m")))
    if not math.isfinite(length) or length <= 1e-9:
        raise ValueError("Element length must be greater than zero.")
    pair = {start_joint, end_joint}
    for row in members:
        if {str(row.get("start_joint")), str(row.get("end_joint"))} == pair:
            raise ValueError(f"An element already connects {start_joint} and {end_joint}.")
    rows = [dict(row) for row in members]
    new_id = (member_id or f"E_MAN_{len(rows)+1:03d}").strip()
    if not new_id or any(str(row.get("member_id", "")).strip() == new_id for row in rows):
        raise ValueError(f"Element ID {new_id!r} is blank or already exists.")
    shape = str(profile.get("section_shape", "PIPE")).upper()
    item: dict[str, Any] = {
        "member_id": new_id, "member_type": member_type.upper(),
        "start_joint": start_joint, "end_joint": end_joint,
        "section_shape": shape, "material": profile.get("material", "S355"),
        "wall_thickness_m": float(profile["wall_thickness_m"]),
    }
    if shape == "PIPE":
        item["outer_diameter_m"] = float(profile["outer_diameter_m"])
        item.update({"section_width_m": None, "section_depth_m": None})
    elif shape in ("BOX", "RHS", "SHS"):
        item.update({"outer_diameter_m": None,
                     "section_width_m": float(profile["section_width_m"]),
                     "section_depth_m": float(profile["section_depth_m"])})
    else:
        raise ValueError(f"Unsupported section shape: {shape}.")
    rows.append(item)
    return rows, new_id


def delete_node(joints: list[dict], members: list[dict], joint_id: str) -> list[dict]:
    """Delete a node only when no element references it."""
    if any(joint_id in (str(m.get("start_joint")), str(m.get("end_joint"))) for m in members):
        raise ValueError(f"Cannot delete {joint_id}: remove or reconnect its elements first.")
    if not any(str(row.get("joint_id")) == joint_id for row in joints):
        raise ValueError(f"Unknown joint ID: {joint_id}.")
    return [dict(row) for row in joints if str(row.get("joint_id")) != joint_id]



def delete_node_and_connected_elements(
    joints: list[dict], members: list[dict], joint_id: str,
    delete_connected_elements: bool = False,
) -> tuple[list[dict], list[dict], list[str]]:
    """Delete a node and, only when explicitly requested, its incident elements."""
    if not any(str(row.get("joint_id")) == str(joint_id) for row in joints):
        raise ValueError(f"Unknown joint ID: {joint_id}.")
    connected = [
        str(row.get("member_id", ""))
        for row in members
        if str(joint_id) in (str(row.get("start_joint")), str(row.get("end_joint")))
    ]
    if connected and not delete_connected_elements:
        raise ValueError(
            f"Node {joint_id} is used by {len(connected)} element(s): "
            + ", ".join(connected)
            + ". Enable the explicit connected-element deletion option first."
        )
    remaining_joints = [
        dict(row) for row in joints if str(row.get("joint_id")) != str(joint_id)
    ]
    remaining_members = [
        dict(row) for row in members
        if str(row.get("start_joint")) != str(joint_id)
        and str(row.get("end_joint")) != str(joint_id)
    ]
    return remaining_joints, remaining_members, connected

def build_canonical_handoff(joints: list[dict], members: list[dict],
                            profiles: list[dict], model_source: str, model_metadata: dict | None = None) -> dict:
    """Validate and publish the exact CAD records consumed by the canonical FEM pages."""
    from .main_structure_model import to_legacy_geometry
    from .geometry_register import validate_geometry
    from .member_assignment import apply_member_assignments, validate_member_assignments

    assignment = validate_member_assignments(members, profiles)
    if not assignment["valid"]:
        raise ValueError("Member assignments are invalid: " + "; ".join(assignment["issues"]))
    assigned_members = apply_member_assignments(members, profiles)
    legacy_joints, _ = to_legacy_geometry(joints, assigned_members)
    _, legacy_members = to_legacy_geometry(joints, assigned_members)
    geometry = validate_geometry(legacy_joints, legacy_members)
    if not geometry["valid"]:
        raise ValueError("Geometry is invalid: " + "; ".join(geometry["issues"]))
    return {
        "schema_version": "2.1",
        "record_type": "main_structure_model",
        "model_source": str(model_source),
        "joints": copy.deepcopy(legacy_joints),
        "members": copy.deepcopy(legacy_members),
        "profile_catalog": copy.deepcopy(profiles),
        "model_metadata": copy.deepcopy(model_metadata or {}),
        "geometry_validation": geometry,
        "assignment_validation": assignment,
        "fem_handoff": {
            "node_identity": "joint_id",
            "member_connectivity": ["start_joint", "end_joint"],
            "section_profile": "profile_id + section dimensions",
            "material": "material_grade + material_properties",
            "local_axes": ["local_y_reference", "section_roll_deg"],
            "end_connections": ["start_connection_type", "end_connection_type"],
            "status": "INPUTS_ASSIGNED_NOT_SOLVED",
        },
        "engineering_status": "REVIEW REQUIRED",
    }


def resolve_plotly_click_target(event: dict, mode: str, member_trace_ids: list[str],
                                joints: list[dict], snap_points: list[tuple]) -> dict | None:
    """Resolve native Plotly selection payloads using curve/point indices."""
    try:
        curve = int(event.get("curveNumber", event.get("curve_number", -1)))
        point = int(event.get("pointNumber", event.get("point_number", event.get("point_index", -1))))
    except (TypeError, ValueError, OverflowError):
        return None
    if mode == "Place node":
        if curve == len(member_trace_ids) and 0 <= point < len(snap_points):
            xyz = tuple(float(v) for v in snap_points[point])
            return {"kind": "snap_node", "xyz": xyz}
        return None
    if mode == "Select / inspect" and 0 <= curve < len(member_trace_ids):
        return {"kind": "member", "member_id": str(member_trace_ids[curve])}
    node_curve = len(member_trace_ids)
    if mode in ("Connect elements", "Select / inspect", "Delete node") and curve == node_curve:
        if 0 <= point < len(joints):
            return {"kind": "node", "joint_id": str(joints[point].get("joint_id"))}
    return None
