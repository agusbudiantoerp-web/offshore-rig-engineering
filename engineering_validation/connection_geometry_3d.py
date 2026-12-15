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
) -> dict:
    values = (plate_width_mm, plate_height_mm, plate_thickness_mm,
              bolt_pitch_mm, bolt_gauge_mm, bolt_edge_mm, bolt_diameter_mm,
              weld_leg_mm, weld_end_return_mm)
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
        result["weld_leg_mm"] = weld_leg_mm
        result["weld_paths_xy_mm"] = [
            [(-half_w + offset, -half_h), (half_w - offset, -half_h)],
            [(half_w, -half_h + offset), (half_w, half_h - offset)],
            [(half_w - offset, half_h), (-half_w + offset, half_h)],
            [(-half_w, half_h - offset), (-half_w, -half_h + offset)],
        ]
    return result
