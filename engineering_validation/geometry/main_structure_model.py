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
                   profile: dict | None = None,
                   top_bay_x_m: float | None = None,
                   top_bay_y_m: float | None = None) -> tuple[list[dict], list[dict]]:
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
    if template in ("Fixed jacket (4-leg)", "Fixed jacket (4-leg, tapered)", "Fixed jacket (6-leg)"):
        tapered = template == "Fixed jacket (4-leg, tapered)"
        x_count = 2 if template != "Fixed jacket (6-leg)" else 3
        levels = [height_m * i / bays_z for i in range(bays_z + 1)]
        top_x = float(top_bay_x_m if top_bay_x_m is not None else bay_x_m)
        top_y = float(top_bay_y_m if top_bay_y_m is not None else bay_y_m)
        if tapered and (not math.isfinite(top_x) or not math.isfinite(top_y) or top_x <= 0 or top_y <= 0):
            raise ValueError("Top jacket widths must be finite positive numbers.")
        for k, z in enumerate(levels):
            ratio = z / height_m
            width_x = bay_x_m + (top_x - bay_x_m) * ratio if tapered else bay_x_m
            width_y = bay_y_m + (top_y - bay_y_m) * ratio if tapered else bay_y_m
            xs = [width_x * i for i in range(x_count)]
            ys = [0.0, width_y]
            if tapered:
                xs = [x + (bay_x_m - width_x) / 2.0 for x in xs]
                ys = [y + (bay_y_m - width_y) / 2.0 for y in ys]
            for j, y in enumerate(ys):
                for i, x in enumerate(xs):
                    joints.append(_joint(f"N_{k}_{j}_{i}", x, y, z))
        def node(k, j, i): return f"N_{k}_{j}_{i}"
        for j in range(2):
            for i in range(x_count):
                for k in range(bays_z):
                    members.append(_member(f"LEG_{j}_{i}_{k+1}", "LEG", node(k,j,i), node(k+1,j,i), profile))
        for k in range(bays_z + 1):
            for j in range(2):
                for i in range(x_count-1):
                    members.append(_member(f"XBR_{k}_{j}_{i}", "HORIZONTAL", node(k,j,i), node(k,j,i+1), profile))
            for i in range(x_count):
                members.append(_member(f"YBR_{k}_{i}", "HORIZONTAL", node(k,0,i), node(k,1,i), profile))
        for k in range(bays_z):
            for j in range(2):
                for i in range(x_count-1):
                    members.append(_member(f"DIAG_X_{k}_{j}_{i}", "BRACE", node(k,j,i), node(k+1,j,i+1), profile))
            for i in range(x_count):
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



def build_custom_pipe_rack(
    x_bay_spacings_m: list[float],
    y_bay_spacings_m: list[float],
    tier_elevations_m: list[float],
    profile: dict,
    add_longitudinal_bracing: bool = True,
    add_transverse_bracing: bool = True,
) -> tuple[list[dict], list[dict]]:
    """Build an editable multi-bay, multi-tier pipe-rack frame.

    X is the rack longitudinal axis, Y is the transverse width and Z is
    elevation. The first tier elevation must be zero (base); remaining
    elevations define pipe-support tiers. Columns are generated at every
    X/Y grid intersection, beams at each elevated tier, and optional
    alternating vertical bracing on the longitudinal side frames and
    transverse end frames. This is a conceptual structural centreline model.
    """
    if not isinstance(profile, dict) or profile.get("section_shape") not in ("PIPE", "BOX", "RHS", "SHS"):
        raise ValueError("A valid PIPE or BOX/RHS/SHS profile is required.")
    for name, values in (
        ("x_bay_spacings_m", x_bay_spacings_m),
        ("y_bay_spacings_m", y_bay_spacings_m),
        ("tier_elevations_m", tier_elevations_m),
    ):
        if not isinstance(values, (list, tuple)) or not values:
            raise ValueError(f"{name} must contain at least one value.")
        try:
            numeric = [float(v) for v in values]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{name} must contain finite numeric values.") from exc
        if not all(math.isfinite(v) for v in numeric):
            raise ValueError(f"{name} must contain finite numeric values.")
        if name != "tier_elevations_m" and any(v <= 0 for v in numeric):
            raise ValueError(f"{name} values must be greater than zero.")
        if name == "tier_elevations_m":
            if len(numeric) < 2 or numeric[0] != 0.0 or any(v < 0 for v in numeric):
                raise ValueError("Tier elevations must start at 0 m and contain at least one upper tier.")
            if numeric != sorted(numeric) or len(set(numeric)) != len(numeric):
                raise ValueError("Tier elevations must be strictly increasing.")
        if name == "x_bay_spacings_m":
            xs_spacing = numeric
        elif name == "y_bay_spacings_m":
            ys_spacing = numeric
        else:
            levels = numeric

    xs = [0.0]
    ys = [0.0]
    for spacing in xs_spacing:
        xs.append(xs[-1] + spacing)
    for spacing in ys_spacing:
        ys.append(ys[-1] + spacing)

    joints = []
    members = []
    def node(k, j, i):
        return f"PR_N_{k}_{j}_{i}"

    for k, z in enumerate(levels):
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                joints.append(_joint(node(k, j, i), x, y, z))

    # Columns between consecutive tiers.
    for k in range(len(levels) - 1):
        for j in range(len(ys)):
            for i in range(len(xs)):
                members.append(_member(
                    f"PR_COL_{k}_{j}_{i}", "COLUMN",
                    node(k, j, i), node(k + 1, j, i), profile
                ))

    # Transverse beams span rack width; longitudinal beams run along rack length.
    for k in range(1, len(levels)):
        for i in range(len(xs)):
            for j in range(len(ys) - 1):
                members.append(_member(
                    f"PR_TB_{k}_{i}_{j}", "BEAM",
                    node(k, j, i), node(k, j + 1, i), profile
                ))
        for j in range(len(ys)):
            for i in range(len(xs) - 1):
                members.append(_member(
                    f"PR_LB_{k}_{j}_{i}", "BEAM",
                    node(k, j, i), node(k, j, i + 1), profile
                ))

    if add_longitudinal_bracing:
        # Brace the two outer longitudinal side frames at every tier interval.
        for k in range(len(levels) - 1):
            for j in (0, len(ys) - 1):
                for i in range(len(xs) - 1):
                    if (i + k) % 2 == 0:
                        start, end = node(k, j, i), node(k + 1, j, i + 1)
                    else:
                        start, end = node(k, j, i + 1), node(k + 1, j, i)
                    members.append(_member(
                        f"PR_LBR_{k}_{j}_{i}", "BRACE", start, end, profile
                    ))

    if add_transverse_bracing:
        # Brace the two end frames across the rack width.
        for k in range(len(levels) - 1):
            for i in (0, len(xs) - 1):
                for j in range(len(ys) - 1):
                    if (j + k) % 2 == 0:
                        start, end = node(k, j, i), node(k + 1, j + 1, i)
                    else:
                        start, end = node(k, j + 1, i), node(k + 1, j, i)
                    members.append(_member(
                        f"PR_TBR_{k}_{i}_{j}", "BRACE", start, end, profile
                    ))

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
    legacy_joints = [dict(r) for r in joints]
    legacy_members = []
    for row in members:
        item = dict(row)
        item.setdefault("member_type", item.get("kind", "OTHER"))
        item.setdefault("section_shape", "PIPE")
        legacy_members.append(item)
    return legacy_joints, legacy_members


def serialize_canonical_model(model: dict) -> str:
    """Serialize a canonical model losslessly as strict UTF-8 JSON."""
    import copy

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
        raise TypeError(f"Unsupported canonical JSON value: {type(value).__name__}")

    payload = json_safe(copy.deepcopy(model))
    try:
        return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False,
                          allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Canonical model cannot be serialized: {exc}") from exc


def deserialize_canonical_model(payload: str | bytes) -> dict:
    """Restore and validate a canonical model from an exported JSON payload."""
    import copy
    from .geometry_register import validate_geometry
    from .member_assignment import validate_member_assignments

    try:
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8")
        model = json.loads(payload)
    except (UnicodeDecodeError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Canonical model JSON is invalid: {exc}") from exc
    if not isinstance(model, dict):
        raise ValueError("Canonical model root must be a JSON object.")
    if model.get("record_type") != "main_structure_model":
        raise ValueError("Unsupported canonical model record_type.")
    if str(model.get("schema_version", "")) not in ("2.1",):
        raise ValueError(f"Unsupported canonical model schema_version: {model.get('schema_version')!r}.")
    joints, members, profiles = model.get("joints"), model.get("members"), model.get("profile_catalog")
    if not isinstance(joints, list) or not isinstance(members, list) or not isinstance(profiles, list):
        raise ValueError("Canonical model requires joints, members and profile_catalog arrays.")
    geometry = validate_geometry(joints, members)
    if not geometry["valid"]:
        raise ValueError("Imported geometry is invalid: " + "; ".join(geometry["issues"]))
    assignments = validate_member_assignments(members, profiles)
    if not assignments["valid"]:
        raise ValueError("Imported member assignments are invalid: " + "; ".join(assignments["issues"]))
    restored = copy.deepcopy(model)
    restored["geometry_validation"] = geometry
    restored["assignment_validation"] = assignments
    restored.setdefault("engineering_status", "REVIEW REQUIRED")
    return restored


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


def invalidate_stale_fem_results(session_state: dict, current_model_signature: str) -> bool:
    """Remove solved FEM artifacts whenever their canonical input fingerprint is stale."""
    solved_signature = session_state.get("s5_signature_solved")
    if solved_signature is None or solved_signature == current_model_signature:
        return False
    for key in ("s5_solved", "s5_assembly", "s5_signature_solved",
                "s5_combo", "s5_api_combo", "s5_api_member_check"):
        session_state.pop(key, None)
    session_state["s5_results_invalidated_reason"] = "Canonical geometry or member assignments changed after the FEM solve."
    return True
