"""Geometry-assisted jacket assembly grouping rules.

The rules classify complete source members; they never split FEM/CAD members.
Ambiguous face assignments and members spanning elevation bands are explicitly
reported for human review rather than silently duplicated or geometrically cut.
"""
from __future__ import annotations

import math
import re


def suggest_jacket_assemblies(
    joints: list[dict],
    members: list[dict],
    *,
    elevation_bands: int = 3,
    coordinate_tolerance_m: float = 1e-6,
) -> dict:
    """Suggest leg/face/bay assemblies from rectangular jacket plan geometry.

    Faces are inferred from the four plan-extreme planes (XMIN/XMAX/YMIN/YMAX).
    Members are assigned once by midpoint elevation. A member whose endpoints
    fall in different elevation bands is flagged as crossing a band boundary;
    it is not cut or duplicated. Members not lying on one identifiable face
    are grouped under CROSS-FACE-REVIEW.
    """
    if isinstance(elevation_bands, bool) or not isinstance(elevation_bands, int) or not 1 <= elevation_bands <= 100:
        raise ValueError("Elevation band count must be an integer from 1 to 100.")
    try:
        tolerance = float(coordinate_tolerance_m)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Coordinate tolerance must be finite and positive.") from exc
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Coordinate tolerance must be finite and positive.")

    joint_map = {str(row.get("joint_id", "")): row for row in joints}
    if len(joint_map) != len(joints) or "" in joint_map:
        raise ValueError("Joint IDs must be non-empty and unique.")
    if not members:
        return {"assemblies": [], "assignments": {}, "member_classification": [],
                "crosses_elevation_band": [], "ambiguous_face_member_ids": [],
                "status": "REVIEW REQUIRED"}
    coordinates = {}
    for jid, row in joint_map.items():
        try:
            xyz = tuple(float(row[key]) for key in ("x_m", "y_m", "z_m"))
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Joint {jid} has invalid coordinates.") from exc
        if not all(math.isfinite(value) for value in xyz):
            raise ValueError(f"Joint {jid} has non-finite coordinates.")
        coordinates[jid] = xyz
    xs = [xyz[0] for xyz in coordinates.values()]
    ys = [xyz[1] for xyz in coordinates.values()]
    zs = [xyz[2] for xyz in coordinates.values()]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    zmin, zmax = min(zs), max(zs)
    if xmax - xmin <= tolerance or ymax - ymin <= tolerance:
        raise ValueError("Jacket plan extents must be greater than coordinate tolerance.")

    def band(z):
        if zmax - zmin <= tolerance:
            return 0
        return min(elevation_bands - 1, max(0, int((z - zmin) / (zmax - zmin) * elevation_bands)))

    def on_plane(value, target):
        return abs(value - target) <= tolerance

    grouped = {}
    assignments = {}
    classifications = []
    crossing = []
    ambiguous = []
    for member in members:
        mid = str(member.get("member_id", ""))
        if not mid or mid in assignments:
            raise ValueError("Member IDs must be non-empty and unique.")
        a_id, b_id = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
        if a_id not in coordinates or b_id not in coordinates:
            raise ValueError(f"Member {mid} references an unknown endpoint.")
        a, b = coordinates[a_id], coordinates[b_id]
        if math.dist(a, b) <= tolerance:
            raise ValueError(f"Member {mid} has zero or near-zero length.")

        face_candidates = []
        if on_plane(a[0], xmin) and on_plane(b[0], xmin): face_candidates.append("XMIN")
        if on_plane(a[0], xmax) and on_plane(b[0], xmax): face_candidates.append("XMAX")
        if on_plane(a[1], ymin) and on_plane(b[1], ymin): face_candidates.append("YMIN")
        if on_plane(a[1], ymax) and on_plane(b[1], ymax): face_candidates.append("YMAX")
        # A vertical leg sits at one plan corner and has negligible plan offset.
        vertical_plan = math.hypot(b[0] - a[0], b[1] - a[1]) <= tolerance
        corner_x = on_plane(a[0], xmin) or on_plane(a[0], xmax)
        corner_y = on_plane(a[1], ymin) or on_plane(a[1], ymax)
        same_corner = (
            (on_plane(a[0], xmin) and on_plane(b[0], xmin) or on_plane(a[0], xmax) and on_plane(b[0], xmax))
            and (on_plane(a[1], ymin) and on_plane(b[1], ymin) or on_plane(a[1], ymax) and on_plane(b[1], ymax))
        )
        zmid = (a[2] + b[2]) / 2.0
        mid_band = band(zmid)
        endpoint_bands = (band(a[2]), band(b[2]))
        crosses = endpoint_bands[0] != endpoint_bands[1]
        if crosses:
            crossing.append(mid)
        if vertical_plan and same_corner:
            xside = "XMIN" if on_plane(a[0], xmin) else "XMAX"
            yside = "YMIN" if on_plane(a[1], ymin) else "YMAX"
            zone = f"LEG-{xside}-{yside}"
            category = "LEG"
        elif len(face_candidates) == 1:
            zone = face_candidates[0]
            category = "FACE"
        else:
            zone = "CROSS-FACE-REVIEW"
            category = "AMBIGUOUS"
            ambiguous.append(mid)
        member_type = re.sub(r"[^A-Z0-9]+", "-", str(member.get("member_type") or "MEMBER").upper()).strip("-") or "MEMBER"
        key = (zone, mid_band, member_type)
        grouped.setdefault(key, []).append(mid)
        classifications.append({
            "member_id": mid, "category": category, "zone": zone,
            "midpoint_elevation_m": zmid, "midpoint_band": mid_band + 1,
            "start_band": endpoint_bands[0] + 1, "end_band": endpoint_bands[1] + 1,
            "crosses_elevation_band": crosses,
            "face_candidates": face_candidates,
        })

    assemblies, assignments = [], {}
    for sequence, ((zone, band_index, member_type), mids) in enumerate(sorted(grouped.items()), 1):
        aid = f"AUTO-{zone}-B{band_index + 1:02d}-{member_type}"
        assemblies.append({
            "assembly_id": aid,
            "name": f"{zone} · elevation band {band_index + 1} · {member_type}",
            "sequence": sequence * 10,
            "suggested": True,
            "breakdown_basis": "PLAN EXTREME FACE / LEG + MIDPOINT ELEVATION",
        })
        for mid in sorted(mids):
            assignments[mid] = aid

    return {
        "assemblies": assemblies,
        "assignments": assignments,
        "member_classification": sorted(classifications, key=lambda row: row["member_id"]),
        "crosses_elevation_band": sorted(crossing),
        "ambiguous_face_member_ids": sorted(ambiguous),
        "status": "REVIEW REQUIRED",
        "basis": (
            "Complete source members grouped by plan-extreme face/leg and midpoint elevation. "
            "Members crossing elevation bands remain whole and are flagged; ambiguous face "
            "members require manual assignment. No physical member splitting is performed."
        ),
    }
