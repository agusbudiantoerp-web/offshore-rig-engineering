"""Project geometry register validation; no structural solver is executed."""
from __future__ import annotations

import math
from collections import Counter


def validate_geometry(joints: list[dict], members: list[dict]) -> dict:
    """Validate identifiers, connectivity, coordinates and pipe/box dimensions."""
    issues: list[str] = []
    joint_ids = [str(row.get("joint_id", "")).strip() for row in joints]
    member_ids = [str(row.get("member_id", "")).strip() for row in members]
    for label, values in (("joint", joint_ids), ("member", member_ids)):
        if any(not value for value in values):
            issues.append(f"One or more {label} IDs are blank.")
        duplicates = sorted(value for value, count in Counter(v for v in values if v).items() if count > 1)
        if duplicates:
            issues.append(f"Duplicate {label} IDs: {', '.join(duplicates)}.")

    joint_map = {}
    coordinate_rows: list[tuple[str, tuple[float, float, float]]] = []
    for index, row in enumerate(joints, start=1):
        jid = str(row.get("joint_id", "")).strip()
        try:
            xyz = tuple(float(row[key]) for key in ("x_m", "y_m", "z_m"))
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            issues.append(f"Joint row {index} ({jid or 'unnamed'}) has invalid finite X/Y/Z coordinates.")
            continue
        for previous_id, previous_xyz in coordinate_rows:
            if math.dist(previous_xyz, xyz) <= 1e-9:
                issues.append(
                    f"Joint {jid or index} is coincident with joint {previous_id} "
                    "within the 1e-9 m geometry tolerance."
                )
                break
        coordinate_rows.append((jid or f"row {index}", xyz))
        if jid:
            joint_map[jid] = xyz

    derived = []
    connected = set()
    for index, row in enumerate(members, start=1):
        mid = str(row.get("member_id", "")).strip()
        start, end = str(row.get("start_joint", "")).strip(), str(row.get("end_joint", "")).strip()
        if not start or not end or start not in joint_map or end not in joint_map:
            issues.append(f"Member row {index} ({mid or 'unnamed'}) references a missing start/end joint.")
            continue
        if start == end:
            issues.append(f"Member {mid or index} has identical start and end joints.")
            continue
        p0, p1 = joint_map[start], joint_map[end]
        length = math.sqrt(sum((b-a)**2 for a,b in zip(p0,p1)))
        if not math.isfinite(length) or length <= 0:
            issues.append(f"Member {mid or index} has zero or invalid length.")
            continue
        raw_shape = row.get("section_shape")
        shape = "PIPE" if raw_shape is None or (isinstance(raw_shape, float) and math.isnan(raw_shape)) or not str(raw_shape).strip() else str(raw_shape).upper()
        try:
            wall = float(row["wall_thickness_m"])
            if not math.isfinite(wall) or wall <= 0:
                raise ValueError
            if shape == "PIPE":
                diameter = float(row["outer_diameter_m"])
                if not math.isfinite(diameter) or not (0 < wall < diameter/2):
                    raise ValueError
                area = math.pi/4 * (diameter**2 - (diameter-2*wall)**2)
                dims = {"outer_diameter_m": diameter, "wall_thickness_m": wall}
            elif shape in ("BOX", "RHS", "SHS"):
                width, depth = float(row["section_width_m"]), float(row["section_depth_m"])
                if not all(math.isfinite(v) for v in (width, depth)) or not (0 < wall < min(width, depth)/2):
                    raise ValueError
                area = width*depth - (width-2*wall)*(depth-2*wall)
                dims = {"section_width_m": width, "section_depth_m": depth, "wall_thickness_m": wall}
            else:
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            if shape == "PIPE":
                issues.append(f"Member {mid or index} has invalid tubular diameter or wall thickness.")
            else:
                issues.append(f"Member {mid or index} has invalid {shape} section dimensions.")
            continue
        derived.append({"member_id": mid, "start_joint": start, "end_joint": end,
                        "length_m": length, "section_shape": shape, **dims,
                        "steel_area_m2": area, "geometric_steel_volume_m3": area*length})
        connected.update((start, end))
    orphaned = sorted(set(joint_ids) - connected - {""})
    if orphaned:
        issues.append(f"Unconnected joints: {', '.join(orphaned)}.")
    return {"valid": not issues and bool(joints) and bool(members), "issues": issues,
            "joint_count": len(joints), "member_count": len(members), "derived_members": derived,
            "unconnected_joint_ids": orphaned,
            "scope": "Geometry input-integrity screening only; no structural analysis or code checks."}
