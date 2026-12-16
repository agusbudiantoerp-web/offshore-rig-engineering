"""Canonical main-structure model builder and legacy geometry-register adapter."""
from __future__ import annotations

import math
import hashlib
import json
from typing import Any


def _joint(joint_id: str, x: float, y: float, z: float) -> dict[str, Any]:
    return {"joint_id": joint_id, "x_m": float(x), "y_m": float(y), "z_m": float(z)}


def _member(member_id: str, kind: str, start: str, end: str, profile: dict) -> dict[str, Any]:
    row = {
        "member_id": member_id, "member_type": kind.upper(),
        "start_joint": start, "end_joint": end,
        "section_shape": profile["section_shape"],
        "material": profile.get("material", "S355"),
    }
    if profile["section_shape"] == "PIPE":
        row.update({
            "outer_diameter_m": float(profile["outer_diameter_m"]),
            "wall_thickness_m": float(profile["wall_thickness_m"]),
            "section_width_m": None, "section_depth_m": None,
        })
    else:
        row.update({
            "outer_diameter_m": None,
            "wall_thickness_m": float(profile["wall_thickness_m"]),
            "section_width_m": float(profile["section_width_m"]),
            "section_depth_m": float(profile["section_depth_m"]),
        })
    return row


def build_template(template: str, bay_x_m: float = 12.0, bay_y_m: float = 12.0,
                   height_m: float = 24.0, bays_z: int = 3,
                   profile: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Generate editable conceptual templates; dimensions are illustrative."""
    profile = profile or {"section_shape": "PIPE", "outer_diameter_m": 1.2,
                          "wall_thickness_m": 0.04, "material": "S355"}
    try:
        bay_x_m, bay_y_m, height_m = (
            float(bay_x_m), float(bay_y_m), float(height_m)
        )
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Template dimensions must be finite positive numbers.") from exc
    if not all(math.isfinite(value) and value > 0
               for value in (bay_x_m, bay_y_m, height_m)):
        raise ValueError("Template dimensions must be finite positive numbers.")
    if isinstance(bays_z, bool) or not isinstance(bays_z, int) or bays_z < 1:
        raise ValueError("bays_z must be a positive integer.")
    joints: list[dict] = []
    members: list[dict] = []
    if template in ("Fixed jacket (4-leg)", "Fixed jacket (6-leg)"):
        xs = [0.0, bay_x_m] if template.endswith("(4-leg)") else [0.0, bay_x_m, 2 * bay_x_m]
        ys = [0.0, bay_y_m]
        levels = [height_m * i / bays_z for i in range(bays_z + 1)]
        for k, z in enumerate(levels):
            for j, y in enumerate(ys):
                for i, x in enumerate(xs):
                    joints.append(_joint(f"N_{k}_{j}_{i}", x, y, z))
        def node(k, j, i): return f"N_{k}_{j}_{i}"
        for j in range(len(ys)):
            for i in range(len(xs)):
                for k in range(bays_z):
                    members.append(_member(f"LEG_{j}_{i}_{k+1}", "LEG", node(k,j,i), node(k+1,j,i), profile))
        for k in range(bays_z + 1):
            for j in range(len(ys)):
                for i in range(len(xs)-1):
                    members.append(_member(f"XBR_{k}_{j}_{i}", "HORIZONTAL", node(k,j,i), node(k,j,i+1), profile))
            for i in range(len(xs)):
                members.append(_member(f"YBR_{k}_{i}", "HORIZONTAL", node(k,0,i), node(k,1,i), profile))
        for k in range(bays_z):
            for j in range(len(ys)):
                for i in range(len(xs)-1):
                    members.append(_member(f"DIAG_X_{k}_{j}_{i}", "BRACE", node(k,j,i), node(k+1,j,i+1), profile))
            for i in range(len(xs)):
                members.append(_member(f"DIAG_Y_{k}_{i}", "BRACE", node(k,0,i), node(k+1,1,i), profile))
    elif template in ("Portal frame", "Pipe rack"):
        span = bay_x_m
        width = bay_y_m
        levels = [0.0, height_m]
        for k, z in enumerate(levels):
            for j, y in enumerate((0.0, width)):
                joints.extend([_joint(f"N_{k}_{j}_0", 0, y, z), _joint(f"N_{k}_{j}_1", span, y, z)])
        members.extend([
            _member("COL_L_F", "COLUMN", "N_0_0_0", "N_1_0_0", profile),
            _member("COL_R_F", "COLUMN", "N_0_0_1", "N_1_0_1", profile),
            _member("BEAM_F", "BEAM", "N_1_0_0", "N_1_0_1", profile),
            _member("COL_L_B", "COLUMN", "N_0_1_0", "N_1_1_0", profile),
            _member("COL_R_B", "COLUMN", "N_0_1_1", "N_1_1_1", profile),
            _member("BEAM_B", "BEAM", "N_1_1_0", "N_1_1_1", profile),
            _member("RAFTER_L", "BRACE", "N_1_0_0", "N_1_1_0", profile),
            _member("RAFTER_R", "BRACE", "N_1_0_1", "N_1_1_1", profile),
        ])
        if template == "Pipe rack":
            for idx, z in enumerate((height_m * 0.35, height_m * 0.68), start=1):
                for j, y in enumerate((0.0, width)):
                    joints.extend([_joint(f"R{idx}_{j}_0", 0, y, z), _joint(f"R{idx}_{j}_1", span, y, z)])
                    members.append(_member(f"RACK_BEAM_{idx}_{j}", "BEAM", f"R{idx}_{j}_0", f"R{idx}_{j}_1", profile))
    else:
        raise ValueError(f"Unsupported template: {template}")
    return joints, members


def build_manual_grid(x_spacings_m: list[float], y_spacings_m: list[float],
                      elevations_m: list[float], profile: dict,
                      add_diagonal_braces: bool = True) -> tuple[list[dict], list[dict]]:
    """Create a Cartesian grid frame with columns, beams and optional bay diagonals."""
    axes = (x_spacings_m, y_spacings_m, elevations_m)
    if any(not values for values in axes):
        raise ValueError("At least one spacing/elevation is required on each axis.")
    if any(not math.isfinite(float(v)) or float(v) <= 0 for v in x_spacings_m + y_spacings_m):
        raise ValueError("Grid spacings must be finite and greater than zero.")
    if any(not math.isfinite(float(v)) or float(v) < 0 for v in elevations_m):
        raise ValueError("Elevations must be finite and non-negative.")
    if len(elevations_m) < 2 or sorted(elevations_m) != list(elevations_m) or len(set(elevations_m)) != len(elevations_m):
        raise ValueError("Provide at least two strictly increasing elevations.")
    xs = [0.0]
    ys = [0.0]
    for value in x_spacings_m: xs.append(xs[-1] + float(value))
    for value in y_spacings_m: ys.append(ys[-1] + float(value))
    zs = [float(v) for v in elevations_m]
    joints = [_joint(f"N_{k}_{j}_{i}", x, y, z)
              for k,z in enumerate(zs) for j,y in enumerate(ys) for i,x in enumerate(xs)]
    def node(k,j,i): return f"N_{k}_{j}_{i}"
    members = []
    for k in range(len(zs)-1):
        for j in range(len(ys)):
            for i in range(len(xs)):
                members.append(_member(f"COL_{k}_{j}_{i}", "COLUMN", node(k,j,i), node(k+1,j,i), profile))
    for k in range(len(zs)):
        for j in range(len(ys)):
            for i in range(len(xs)-1):
                members.append(_member(f"BEAM_X_{k}_{j}_{i}", "BEAM", node(k,j,i), node(k,j,i+1), profile))
        for i in range(len(xs)):
            for j in range(len(ys)-1):
                members.append(_member(f"BEAM_Y_{k}_{j}_{i}", "BEAM", node(k,j,i), node(k,j+1,i), profile))
    if add_diagonal_braces:
        for k in range(len(zs)-1):
            for j in range(len(ys)-1):
                for i in range(len(xs)-1):
                    members.append(_member(f"BRACE_XY_{k}_{j}_{i}", "BRACE", node(k,j,i), node(k+1,j+1,i+1), profile))
    return joints, members


def to_legacy_geometry(joints: list[dict], members: list[dict]) -> tuple[list[dict], list[dict]]:
    """Preserve legacy keys while carrying explicit section shape for newer consumers."""
    legacy_joints = [{"joint_id": r["joint_id"], "x_m": r["x_m"], "y_m": r["y_m"], "z_m": r["z_m"]} for r in joints]
    legacy_members = []
    for row in members:
        item = dict(row)
        item.setdefault("member_type", item.get("kind", "OTHER"))
        item.setdefault("section_shape", "PIPE")
        legacy_members.append(item)
    return legacy_joints, legacy_members


def canonical_model_signature(model: dict) -> str:
    """Stable fingerprint of every canonical input that can affect FEM results."""
    def json_safe(value):
        if isinstance(value, dict):
            return {str(k): json_safe(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [json_safe(v) for v in value]
        if hasattr(value, "item"):
            try:
                return json_safe(value.item())
            except (TypeError, ValueError):
                pass
        if isinstance(value, float) and not math.isfinite(value):
            return None
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return str(value)

    try:
        payload = json.dumps(json_safe(model), sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Canonical model cannot be fingerprinted: {exc}") from exc
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
