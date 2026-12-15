"""Project geometry register validation; no structural solver is executed."""
from __future__ import annotations

import math
from collections import Counter


def validate_geometry(joints: list[dict], members: list[dict]) -> dict:
    """Validate identifiers, connectivity, coordinates and tubular dimensions.

    This is input-integrity screening only, not structural/code verification.
    """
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
    for index, row in enumerate(joints, start=1):
        jid = str(row.get("joint_id", "")).strip()
        try:
            xyz = tuple(float(row[key]) for key in ("x_m", "y_m", "z_m"))
            if not all(math.isfinite(value) for value in xyz):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            issues.append(f"Joint row {index} ({jid or 'unnamed'}) has invalid finite X/Y/Z coordinates.")
            continue
        if jid:
            joint_map[jid] = xyz

    derived = []
    connected = set()
    for index, row in enumerate(members, start=1):
        mid = str(row.get("member_id", "")).strip()
        start = str(row.get("start_joint", "")).strip()
        end = str(row.get("end_joint", "")).strip()
        if not start or not end or start not in joint_map or end not in joint_map:
            issues.append(f"Member row {index} ({mid or 'unnamed'}) references a missing start/end joint.")
            continue
        if start == end:
            issues.append(f"Member {mid or index} has identical start and end joints.")
            continue
        p0, p1 = joint_map[start], joint_map[end]
        length = math.sqrt(sum((b - a) ** 2 for a, b in zip(p0, p1)))
        if not math.isfinite(length) or length <= 0.0:
            issues.append(f"Member {mid or index} has zero or invalid length.")
            continue
        try:
            diameter = float(row["outer_diameter_m"])
            wall = float(row["wall_thickness_m"])
            if not math.isfinite(diameter) or diameter <= 0.0:
                raise ValueError
            if not math.isfinite(wall) or not (0.0 < wall < diameter / 2.0):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            issues.append(f"Member {mid or index} has invalid tubular diameter or wall thickness.")
            continue
        area = math.pi / 4.0 * (diameter**2 - (diameter - 2.0 * wall)**2)
        derived.append({
            "member_id": mid,
            "start_joint": start,
            "end_joint": end,
            "length_m": length,
            "outer_diameter_m": diameter,
            "wall_thickness_m": wall,
            "steel_area_m2": area,
            "geometric_steel_volume_m3": area * length,
        })
        connected.update((start, end))

    orphaned = sorted(set(joint_ids) - connected - {""})
    if orphaned:
        issues.append(f"Unconnected joints: {', '.join(orphaned)}.")

    return {
        "valid": not issues and bool(joints) and bool(members),
        "issues": issues,
        "joint_count": len(joints),
        "member_count": len(members),
        "derived_members": derived,
        "unconnected_joint_ids": orphaned,
        "scope": "Geometry input-integrity screening only; no structural analysis or code checks.",
    }
