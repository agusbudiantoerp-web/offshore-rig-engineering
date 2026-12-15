"""Parametric conceptual 3D geometry for connection-detail visualization.

Geometry is for visualization and dimensional coordination only. It is not a
fabrication model, finite-element mesh, or code-compliance calculation.
"""
from __future__ import annotations

import math


def build_connection_geometry(
    connection_type: str,
    plate_width_mm: float,
    plate_height_mm: float,
    plate_thickness_mm: float,
    bolt_rows: int = 2,
    bolt_columns: int = 2,
    bolt_pitch_mm: float = 60.0,
    bolt_gauge_mm: float = 60.0,
    bolt_edge_mm: float = 30.0,
    bolt_diameter_mm: float = 20.0,
    weld_leg_mm: float = 8.0,
    weld_end_return_mm: float = 0.0,
    effective_weld_length_mm: float | None = None,
) -> dict:
    values = (plate_width_mm, plate_height_mm, plate_thickness_mm,
              bolt_pitch_mm, bolt_gauge_mm, bolt_edge_mm, bolt_diameter_mm,
              weld_leg_mm, weld_end_return_mm,
              effective_weld_length_mm if effective_weld_length_mm is not None else 0.0)
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("All connection geometry values must be finite.")
    if min(plate_width_mm, plate_height_mm, plate_thickness_mm) <= 0:
        raise ValueError("Plate dimensions must be greater than zero.")
    if connection_type not in {"BOLTED", "WELDED_FIXED"}:
        raise ValueError("connection_type must be BOLTED or WELDED_FIXED.")

    # Local connection coordinate system: plate lies in XY, thickness in Z.
    half_w, half_h = plate_width_mm / 2.0, plate_height_mm / 2.0
    corners = [
        (-half_w, -half_h), (half_w, -half_h),
        (half_w, half_h), (-half_w, half_h),
    ]
    result = {
        "connection_type": connection_type,
        "units": "mm",
        "coordinate_system": "Local: plate XY plane; thickness along Z",
        "plate": {
            "width_mm": plate_width_mm,
            "height_mm": plate_height_mm,
            "thickness_mm": plate_thickness_mm,
            "corners_xy_mm": corners,
            "z_faces_mm": [-plate_thickness_mm / 2.0, plate_thickness_mm / 2.0],
        },
        "bolt_centres_xy_mm": [],
        "weld_paths_xy_mm": [],
        "visualization_only": True,
    }

    if connection_type == "BOLTED":
        if int(bolt_rows) != bolt_rows or int(bolt_columns) != bolt_columns or bolt_rows < 1 or bolt_columns < 1:
            raise ValueError("Bolt rows and columns must be positive integers.")
        if min(bolt_pitch_mm, bolt_gauge_mm, bolt_edge_mm, bolt_diameter_mm) <= 0:
            raise ValueError("Bolt layout dimensions and diameter must be positive.")
        required_width = 2 * bolt_edge_mm + (bolt_columns - 1) * bolt_gauge_mm
        required_height = 2 * bolt_edge_mm + (bolt_rows - 1) * bolt_pitch_mm
        if required_width > plate_width_mm or required_height > plate_height_mm:
            raise ValueError("Bolt layout plus edge distances does not fit inside the plate dimensions.")
        xs = [
            -((bolt_columns - 1) * bolt_gauge_mm) / 2.0 + i * bolt_gauge_mm
            for i in range(bolt_columns)
        ]
        ys = [
            -((bolt_rows - 1) * bolt_pitch_mm) / 2.0 + i * bolt_pitch_mm
            for i in range(bolt_rows)
        ]
        result["bolt_centres_xy_mm"] = [(x, y) for y in ys for x in xs]
        result["bolt_diameter_mm"] = bolt_diameter_mm
        result["bolt_rows"] = int(bolt_rows)
        result["bolt_columns"] = int(bolt_columns)
    else:
        if weld_leg_mm <= 0 or weld_end_return_mm < 0:
            raise ValueError("Weld leg must be positive and end return cannot be negative.")
        offset = min(weld_end_return_mm, half_w, half_h)
        corners_path = [
            (-half_w + offset, -half_h), (half_w - offset, -half_h),
            (half_w, -half_h + offset), (half_w, half_h - offset),
            (half_w - offset, half_h), (-half_w + offset, half_h),
            (-half_w, half_h - offset), (-half_w, -half_h + offset),
            (-half_w + offset, -half_h),
        ]
        perimeter = sum(
            math.hypot(end[0] - start[0], end[1] - start[1])
            for start, end in zip(corners_path[:-1], corners_path[1:])
        )
        target_length = perimeter if effective_weld_length_mm is None else float(effective_weld_length_mm)
        if target_length <= 0 or target_length > perimeter + 1e-9:
            raise ValueError(
                f"Effective weld length must be > 0 and no greater than the available "
                f"weld path length ({perimeter:.3f} mm)."
            )
        remaining = target_length
        paths = []
        for start, end in zip(corners_path[:-1], corners_path[1:]):
            if remaining <= 1e-9:
                break
            segment_length = math.hypot(end[0] - start[0], end[1] - start[1])
            used = min(remaining, segment_length)
            fraction = used / segment_length if segment_length else 0.0
            clipped_end = (
                start[0] + fraction * (end[0] - start[0]),
                start[1] + fraction * (end[1] - start[1]),
            )
            if used > 0:
                paths.append([start, clipped_end])
            remaining -= used
        result["weld_leg_mm"] = weld_leg_mm
        result["effective_weld_length_mm"] = target_length
        result["available_weld_path_length_mm"] = perimeter
        result["weld_paths_xy_mm"] = paths
    return result



def place_connection_geometry_3d(
    geometry: dict,
    origin_m: tuple[float, float, float] | list[float],
    member_axis: tuple[float, float, float] | list[float],
) -> dict:
    """Place local connection geometry at a joint using a deterministic member-aligned frame.

    The local plate normal is aligned with the supplied primary-member axis.
    This is a visualization convention only; actual joint eccentricities,
    tubular intersections, gusset planes and fabrication fit-up are not solved.
    """
    import numpy as np

    origin = np.asarray(origin_m, dtype=float)
    axis = np.asarray(member_axis, dtype=float)
    if origin.shape != (3,) or axis.shape != (3,) or not np.all(np.isfinite(origin)) or not np.all(np.isfinite(axis)):
        raise ValueError("origin_m and member_axis must be finite 3D vectors.")
    norm = float(np.linalg.norm(axis))
    if norm <= 1e-12:
        raise ValueError("member_axis must have non-zero length.")
    normal = axis / norm
    reference = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(normal, reference))) > 0.95:
        reference = np.array([0.0, 1.0, 0.0])
    local_x = np.cross(reference, normal)
    local_x /= np.linalg.norm(local_x)
    local_y = np.cross(normal, local_x)

    def transform(x_mm: float, y_mm: float, z_mm: float) -> list[float]:
        point = origin + (x_mm / 1000.0) * local_x + (y_mm / 1000.0) * local_y + (z_mm / 1000.0) * normal
        return [float(value) for value in point]

    plate = geometry["plate"]
    w, h, t = plate["width_mm"] / 2.0, plate["height_mm"] / 2.0, plate["thickness_mm"] / 2.0
    local_vertices = [
        (-w, -h, -t), (w, -h, -t), (w, h, -t), (-w, h, -t),
        (-w, -h, t), (w, -h, t), (w, h, t), (-w, h, t),
    ]
    return {
        "plate_vertices_m": [transform(*point) for point in local_vertices],
        "bolt_centres_m": [transform(x, y, 0.0) for x, y in geometry.get("bolt_centres_xy_mm", [])],
        "bolt_shank_ends_m": [
            [transform(x, y, -t * 1.8), transform(x, y, t * 1.8)]
            for x, y in geometry.get("bolt_centres_xy_mm", [])
        ],
        "weld_paths_m": [
            [transform(point[0], point[1], t) for point in path]
            for path in geometry.get("weld_paths_xy_mm", [])
        ],
        "local_frame": {
            "x_axis_global": local_x.tolist(),
            "y_axis_global": local_y.tolist(),
            "normal_global": normal.tolist(),
        },
        "placement_basis": "plate normal aligned with selected primary member axis",
        "visualization_only": True,
    }


def build_tubular_joint_intersections(
    joint_xyz_m: tuple[float, float, float] | list[float],
    members: list[dict],
    circumferential_samples: int = 180,
) -> dict:
    """Calculate cylinder-cylinder surface intersection curves at a tubular joint.

    Each member dictionary requires member_id, kind, start_xyz_m, end_xyz_m,
    and diameter_m. The chord is selected from LEG members first, otherwise
    the largest-OD member. Returned curves are exact analytical intersections
    of ideal, straight, circular, *infinite* cylinder surfaces, clipped to the
    finite axial extents of both members. This does not trim shell meshes or
    model weld preparation, wall thickness, offsets, ovality or fabrication.
    """
    import numpy as np

    joint = np.asarray(joint_xyz_m, dtype=float)
    if joint.shape != (3,) or not np.all(np.isfinite(joint)):
        raise ValueError("joint_xyz_m must be a finite 3D coordinate.")
    if not isinstance(members, list) or len(members) < 2:
        raise ValueError("At least two connected tubular members are required.")
    if isinstance(circumferential_samples, bool) or not isinstance(circumferential_samples, int) or circumferential_samples < 24:
        raise ValueError("circumferential_samples must be an integer >= 24.")

    parsed = []
    for item in members:
        try:
            start = np.asarray(item["start_xyz_m"], dtype=float)
            end = np.asarray(item["end_xyz_m"], dtype=float)
            diameter = float(item["diameter_m"])
            member_id = str(item["member_id"])
            kind = str(item["kind"]).upper()
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Each member needs id, kind, endpoints and diameter.") from exc
        if start.shape != (3,) or end.shape != (3,) or not np.all(np.isfinite([start, end])):
            raise ValueError(f"Member {member_id} endpoints must be finite 3D coordinates.")
        if not math.isfinite(diameter) or diameter <= 0:
            raise ValueError(f"Member {member_id} diameter must be positive and finite.")
        distances = (np.linalg.norm(start - joint), np.linalg.norm(end - joint))
        if min(distances) > 1e-7:
            raise ValueError(f"Member {member_id} does not terminate at the selected joint.")
        far = end if distances[0] <= distances[1] else start
        vector = far - joint
        length = float(np.linalg.norm(vector))
        if length <= 1e-10:
            raise ValueError(f"Member {member_id} has zero length at the selected joint.")
        parsed.append({
            "member_id": member_id, "kind": kind, "far": far,
            "axis": vector / length, "length": length, "radius": diameter / 2.0,
        })

    chord = next((m for m in parsed if m["kind"] == "LEG"),
                 max(parsed, key=lambda m: m["radius"]))
    chord_axis = chord["axis"]
    projection = np.eye(3) - np.outer(chord_axis, chord_axis)
    angles = np.linspace(0.0, 2.0 * math.pi, circumferential_samples, endpoint=False)
    curves = []
    for branch in parsed:
        if branch["member_id"] == chord["member_id"]:
            continue
        u = branch["axis"]
        # Stable orthonormal basis normal to the branch centreline.
        reference = np.array([0.0, 0.0, 1.0])
        if abs(float(np.dot(u, reference))) > 0.95:
            reference = np.array([0.0, 1.0, 0.0])
        e1 = np.cross(u, reference)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(u, e1)
        points = []
        for angle in angles:
            radial = branch["radius"] * (math.cos(angle) * e1 + math.sin(angle) * e2)
            # Point = joint + s*u + radial; solve distance-to-chord-axis = R_chord.
            a = float(u @ projection @ u)
            b = 2.0 * float(u @ projection @ radial)
            c = float(radial @ projection @ radial - chord["radius"] ** 2)
            if a <= 1e-12:
                continue  # Parallel cylinder axes: no isolated intersection curve.
            discriminant = b*b - 4.0*a*c
            if discriminant < -1e-10:
                continue
            root = math.sqrt(max(0.0, discriminant))
            candidates = sorted(((-b-root)/(2*a), (-b+root)/(2*a)))
            chosen = None
            for distance in candidates:
                if distance < -1e-8 or distance > branch["length"] + 1e-8:
                    continue
                point = joint + max(0.0, distance) * u + radial
                chord_station = float(np.dot(point - joint, chord_axis))
                if -1e-8 <= chord_station <= chord["length"] + 1e-8:
                    chosen = point
                    break
            if chosen is not None:
                points.append(chosen.tolist())
        if len(points) >= 12:
            curves.append({
                "branch_member_id": branch["member_id"],
                "chord_member_id": chord["member_id"],
                "points_xyz_m": points,
                "point_count": len(points),
            })
    return {
        "joint_xyz_m": joint.tolist(),
        "chord_member_id": chord["member_id"],
        "intersection_curves": curves,
        "geometry_basis": "ideal circular cylinder surface intersection, finite member extents",
        "visualization_only": True,
        "limitations": [
            "No shell surface trimming or Boolean cut-out is performed.",
            "No weld preparation, weld throat, local strength or code check is calculated.",
            "No member eccentricity, wall thickness, ovality, taper or fabrication tolerance is included.",
        ],
    }
