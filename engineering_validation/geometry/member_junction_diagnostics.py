"""Topology-only diagnostics for member junctions in the canonical CAD model.

This module checks shared-node connectivity and near-coincident joint coordinates.
It does not calculate tube/box surface intersections or fabricate joint geometry.
"""
from __future__ import annotations

import math
from itertools import combinations


def diagnose_member_junctions(
    joints: list[dict],
    members: list[dict],
    coincident_tolerance_m: float = 1e-6,
) -> dict:
    """Report shared-node incidence, member-pair angles and near-coincident joints."""
    tolerance = float(coincident_tolerance_m)
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("coincident_tolerance_m must be finite and positive.")

    joint_by_id = {}
    coordinates = {}
    for joint in joints:
        joint_id = str(joint.get("joint_id", "")).strip()
        if not joint_id:
            raise ValueError("Every joint must have a non-empty joint_id.")
        if joint_id in joint_by_id:
            raise ValueError(f"Duplicate joint_id: {joint_id}.")
        try:
            xyz = tuple(float(joint[key]) for key in ("x_m", "y_m", "z_m"))
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Joint {joint_id} must have finite x_m, y_m and z_m.") from exc
        if not all(math.isfinite(value) for value in xyz):
            raise ValueError(f"Joint {joint_id} must have finite x_m, y_m and z_m.")
        joint_by_id[joint_id] = joint
        coordinates[joint_id] = xyz

    member_by_id = {}
    incident = {joint_id: [] for joint_id in joint_by_id}
    for member in members:
        member_id = str(member.get("member_id", "")).strip()
        if not member_id:
            raise ValueError("Every member must have a non-empty member_id.")
        if member_id in member_by_id:
            raise ValueError(f"Duplicate member_id: {member_id}.")
        start = str(member.get("start_joint", ""))
        end = str(member.get("end_joint", ""))
        if start not in joint_by_id or end not in joint_by_id:
            raise ValueError(
                f"Member {member_id} references an unknown start/end joint ({start}, {end})."
            )
        if start == end or coordinates[start] == coordinates[end]:
            raise ValueError(f"Member {member_id} has zero geometric length.")
        member_by_id[member_id] = member
        incident[start].append((member, end))
        incident[end].append((member, start))

    junctions = []
    for joint_id, connected in incident.items():
        if len(connected) < 2:
            continue
        pair_rows = []
        for (member_a, other_a), (member_b, other_b) in combinations(connected, 2):
            origin = coordinates[joint_id]
            va = tuple(coordinates[other_a][i] - origin[i] for i in range(3))
            vb = tuple(coordinates[other_b][i] - origin[i] for i in range(3))
            la = math.sqrt(sum(value * value for value in va))
            lb = math.sqrt(sum(value * value for value in vb))
            cosine = sum(va[i] * vb[i] for i in range(3)) / (la * lb)
            angle = math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
            pair_rows.append({
                "member_a": member_a["member_id"],
                "member_b": member_b["member_id"],
                "member_type_a": str(member_a.get("member_type", "UNSPECIFIED")).upper(),
                "member_type_b": str(member_b.get("member_type", "UNSPECIFIED")).upper(),
                "section_shape_a": str(member_a.get("section_shape", "UNSPECIFIED")).upper(),
                "section_shape_b": str(member_b.get("section_shape", "UNSPECIFIED")).upper(),
                "included_angle_deg": angle,
            })
        junctions.append({
            "joint_id": joint_id,
            "coordinates_m": coordinates[joint_id],
            "incident_member_ids": sorted(row[0]["member_id"] for row in connected),
            "incident_count": len(connected),
            "member_pairs": pair_rows,
            "assessment": "SHARED_NODE_TOPOLOGY_ONLY",
        })

    near_coincident = []
    joint_ids = list(coordinates)
    for joint_a, joint_b in combinations(joint_ids, 2):
        delta = [coordinates[joint_a][i] - coordinates[joint_b][i] for i in range(3)]
        distance = math.sqrt(sum(value * value for value in delta))
        if distance <= tolerance:
            near_coincident.append({
                "joint_a": joint_a,
                "joint_b": joint_b,
                "distance_m": distance,
                "assessment": "DISTINCT_IDS_WITHIN_TOLERANCE",
            })

    isolated = sorted(joint_id for joint_id, connected in incident.items() if not connected)
    return {
        "joint_count": len(joint_by_id),
        "member_count": len(member_by_id),
        "junction_count": len(junctions),
        "junctions": junctions,
        "near_coincident_joint_pairs": near_coincident,
        "isolated_joint_ids": isolated,
        "scope": "TOPOLOGY_AND_CENTERLINE_COORDINATES_ONLY",
        "surface_intersection_checked": False,
        "fabrication_geometry_checked": False,
    }
