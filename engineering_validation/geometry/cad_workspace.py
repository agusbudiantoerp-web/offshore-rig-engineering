"""CAD-style manual node/element editing primitives for the canonical jacket model."""
from __future__ import annotations

import math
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
