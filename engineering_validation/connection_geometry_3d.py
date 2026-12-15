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
