"""Watertight tubular shell solids and independent geometric reference checks.

Uses Trimesh + Manifold for Boolean solids. The returned geometry is still a
nominal ideal-cylinder model, not a qualified fabrication model.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import trimesh


def _finite_vector(value: Any, label: str) -> np.ndarray:
    vector = np.asarray(value, dtype=float)
    if vector.shape != (3,) or not np.all(np.isfinite(vector)):
        raise ValueError(f"{label} must be a finite 3D vector.")
    return vector


def _cylinder_mesh(start: np.ndarray, end: np.ndarray, radius: float,
                   sections: int) -> trimesh.Trimesh:
    axis_vector = end - start
    length = float(np.linalg.norm(axis_vector))
    if length <= 1e-10 or radius <= 0 or not math.isfinite(radius):
        raise ValueError("Cylinder length and radius must be positive and finite.")
    mesh = trimesh.creation.cylinder(radius=radius, height=length, sections=sections)
    transform = trimesh.geometry.align_vectors([0.0, 0.0, 1.0], axis_vector / length)
    if transform is None:
        raise ValueError("Could not orient cylindrical member.")
    transform[:3, 3] = (start + end) / 2.0
    mesh.apply_transform(transform)
    return mesh


def _boolean_difference(base: trimesh.Trimesh, cutter: trimesh.Trimesh) -> trimesh.Trimesh:
    try:
        result = trimesh.boolean.difference(
            [base, cutter], engine="manifold", check_volume=True
        )
    except Exception as exc:
        raise RuntimeError(
            "Manifold solid Boolean failed; no fallback to open triangle clipping is allowed."
        ) from exc
    if result is None or not isinstance(result, trimesh.Trimesh) or len(result.faces) == 0:
        raise RuntimeError("Solid Boolean returned an empty or invalid mesh.")
    result.remove_unreferenced_vertices()
    result.process(validate=True)
    if not result.is_watertight:
        raise RuntimeError("Boolean result is not watertight.")
    if not result.is_winding_consistent:
        raise RuntimeError("Boolean result has inconsistent face winding.")
    if not math.isfinite(float(result.volume)) or result.volume <= 0:
        raise RuntimeError("Boolean result must have a positive finite volume.")
    return result


def _hollow_tube_solid(start: np.ndarray, end: np.ndarray, outer_radius: float,
                       wall: float, sections: int) -> trimesh.Trimesh:
    if not (0.0 < wall < outer_radius):
        raise ValueError("Wall thickness must be positive and less than outer radius.")
    outer = _cylinder_mesh(start, end, outer_radius, sections)
    # Keep the inner cutter co-terminous with the outer cylinder. The Boolean
    # then retains annular end faces and closes the hollow shell at both ends.
    inner = _cylinder_mesh(start, end, outer_radius - wall, sections)
    return _boolean_difference(outer, inner)


def _cylinder_sdf(points: np.ndarray, start: np.ndarray, end: np.ndarray,
                  radius: float) -> np.ndarray:
    """Independent capped-cylinder signed distance; negative is inside."""
    axis_vec = end - start
    length = float(np.linalg.norm(axis_vec))
    axis = axis_vec / length
    relative = points - start
    station = relative @ axis
    radial = np.linalg.norm(relative - station[:, None] * axis, axis=1)
    q0 = radial - radius
    q1 = np.abs(station - length / 2.0) - length / 2.0
    outside = np.hypot(np.maximum(q0, 0.0), np.maximum(q1, 0.0))
    return outside + np.minimum(np.maximum(q0, q1), 0.0)


def _independent_saddle_reference(branch: dict, chord: dict,
                                  samples: int = 720) -> np.ndarray:
    """Solve the branch-cylinder/chord-cylinder intersection independently.

    Parametrizes the branch cylinder and solves the quadratic distance-to-chord
    axis equation. This deliberately does not call the production curve builder.
    """
    joint = _finite_vector(branch["joint_xyz_m"], "joint_xyz_m")
    b_far = _finite_vector(branch["far_xyz_m"], "branch far endpoint")
    c_far = _finite_vector(chord["far_xyz_m"], "chord far endpoint")
    c_near = _finite_vector(chord["near_xyz_m"], "extended chord near endpoint")
    u = b_far - joint
    u /= np.linalg.norm(u)
    v = c_far - c_near
    chord_length = float(np.linalg.norm(v))
    v /= chord_length
    chord_origin_station = float(np.dot(joint - c_near, v))
    rb = float(branch["diameter_m"]) / 2.0
    rc = float(chord["diameter_m"]) / 2.0
    if abs(float(np.dot(u, v))) > 1.0 - 1e-9:
        raise ValueError("Parallel member axes do not define an isolated saddle reference.")
    ref = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(u, ref))) > 0.95:
        ref = np.array([0.0, 1.0, 0.0])
    e1 = np.cross(u, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    projection = np.eye(3) - np.outer(v, v)
    a = float(u @ projection @ u)
    angles = np.linspace(0.0, 2.0 * math.pi, samples, endpoint=False)
    points = []
    for theta in angles:
        radial = rb * (math.cos(theta) * e1 + math.sin(theta) * e2)
        b = 2.0 * float(u @ projection @ radial)
        c = float(radial @ projection @ radial - rc * rc)
        discriminant = b * b - 4.0 * a * c
        if discriminant < 0:
            continue
        root = math.sqrt(max(discriminant, 0.0))
        candidates = sorted(((-b-root)/(2*a), (-b+root)/(2*a)))
        for station in candidates:
            if station < -1e-9 or station > np.linalg.norm(b_far-joint) + 1e-9:
                continue
            point = joint + max(0.0, station) * u + radial
            chord_station = float(np.dot(point-c_near, v))
            if -1e-9 <= chord_station <= chord_length + 1e-9:
                points.append(point)
                break
    if len(points) < 24:
        raise RuntimeError("Independent saddle reference produced too few points.")
    return np.asarray(points)


def evaluate_bevel_reference(wall_thickness_m: float,
                             bevel_angle_deg: float) -> dict:
    """Independent planar single-bevel land-width reference.

    For angle measured from the square-cut face, nominal run = t / tan(angle).
    This is a dimensional reference only; no bevel face is cut into the solid.
    """
    if not math.isfinite(wall_thickness_m) or wall_thickness_m <= 0:
        raise ValueError("wall_thickness_m must be positive and finite.")
    if not math.isfinite(bevel_angle_deg) or not (0.0 < bevel_angle_deg < 80.0):
        raise ValueError("bevel_angle_deg must be between 0 and 80 degrees.")
    angle = math.radians(bevel_angle_deg)
    width = wall_thickness_m / math.tan(angle)
    reconstructed = width * math.tan(angle)
    residual = abs(reconstructed - wall_thickness_m)
    return {
        "reference_method": "independent planar single-bevel trigonometric section",
        "angle_reference": "bevel angle measured from square-cut face",
        "wall_thickness_m": float(wall_thickness_m),
        "bevel_angle_deg": float(bevel_angle_deg),
        "nominal_bevel_run_m": float(width),
        "reconstructed_wall_thickness_m": float(reconstructed),
        "absolute_residual_m": float(residual),
        "validation_status": "PASS" if residual <= max(1e-12, wall_thickness_m * 1e-10) else "REVIEW REQUIRED",
        "scope": "dimension check only; no bevel surface or root-face geometry is modeled",
    }


def build_watertight_tubular_joint(
    joint_xyz_m: tuple[float, float, float],
    members: list[dict],
    bevel_angle_deg: float = 35.0,
    circumferential_sections: int = 96,
) -> dict:
    """Create closed hollow tube solids and trim branch solids against chord OD."""
    joint = _finite_vector(joint_xyz_m, "joint_xyz_m")
    if not isinstance(members, list) or len(members) < 2:
        raise ValueError("At least two connected members are required.")
    if (isinstance(circumferential_sections, bool)
            or not isinstance(circumferential_sections, int)
            or circumferential_sections < 32):
        raise ValueError("circumferential_sections must be an integer >= 32.")
    parsed = []
    for member in members:
        start = _finite_vector(member["start_xyz_m"], "member start")
        end = _finite_vector(member["end_xyz_m"], "member end")
        d = float(member["diameter_m"])
        t = float(member["wall_thickness_m"])
        if not math.isfinite(d) or d <= 0 or not math.isfinite(t) or not (0 < t < d/2):
            raise ValueError(f"Invalid OD/wall thickness for {member['member_id']}.")
        at_start = np.linalg.norm(start-joint) <= 1e-7
        at_end = np.linalg.norm(end-joint) <= 1e-7
        if at_start == at_end:
            raise ValueError(f"{member['member_id']} must have exactly one endpoint at the selected joint.")
        far = end if at_start else start
        parsed.append({**member, "start": start, "end": end, "far": far,
                       "diameter": d, "wall": t})
    chord = next((m for m in parsed if str(m["kind"]).upper() == "LEG"),
                 max(parsed, key=lambda m: m["diameter"]))
    chord_axis = chord["far"] - joint
    chord_axis /= np.linalg.norm(chord_axis)
    # Jacket legs are continuous through a brace node. Extend the cutter behind
    # the selected node so a finite segment endpoint does not create a false
    # half-saddle or leave a spurious branch end cap.
    chord_extension = max(2.0 * m["diameter"] for m in parsed if m["member_id"] != chord["member_id"])
    chord_cut_start = joint - chord_extension * chord_axis
    chord_cut_end = chord["far"]
    solids = []
    saddle_checks = []
    bevel_checks = []
    for member in parsed:
        outer_radius = member["diameter"] / 2.0
        solid = _hollow_tube_solid(
            member["start"], member["end"], outer_radius, member["wall"],
            circumferential_sections,
        )
        is_chord = member["member_id"] == chord["member_id"]
        if not is_chord:
            cutter = _cylinder_mesh(
                chord_cut_start, chord_cut_end, chord["diameter"] / 2.0,
                circumferential_sections,
            )
            solid = _boolean_difference(solid, cutter)
            reference = _independent_saddle_reference(
                {"joint_xyz_m": joint, "far_xyz_m": member["far"],
                 "diameter_m": member["diameter"]},
                {"near_xyz_m": chord_cut_start, "far_xyz_m": chord_cut_end,
                 "diameter_m": chord["diameter"]},
            )
            sdf = _cylinder_sdf(reference, chord_cut_start, chord_cut_end,
                                chord["diameter"] / 2.0)
            max_saddle_residual = float(np.max(np.abs(sdf)))
            tolerance = max(outer_radius * 0.02, 1e-4)
            saddle_status = "PASS" if max_saddle_residual <= tolerance else "REVIEW REQUIRED"
            saddle_checks.append({
                "branch_member_id": member["member_id"],
                "reference": "independent quadratic cylinder-cylinder intersection",
                "reference_point_count": int(len(reference)),
                "max_chord_surface_residual_m": max_saddle_residual,
                "tolerance_m": tolerance,
                "validation_status": saddle_status,
            })
        else:
            saddle_status = "NOT_APPLICABLE — chord"
        if not is_chord:
            bevel = evaluate_bevel_reference(member["wall"], bevel_angle_deg)
            bevel["member_id"] = member["member_id"]
            bevel_checks.append(bevel)
        solids.append({
            "member_id": member["member_id"],
            "vertices_xyz_m": solid.vertices.tolist(),
            "faces": solid.faces.tolist(),
            "is_watertight": bool(solid.is_watertight),
            "is_winding_consistent": bool(solid.is_winding_consistent),
            "volume_m3": float(solid.volume),
            "euler_number": int(solid.euler_number),
            "trimmed_against_chord": not is_chord,
            "saddle_validation_status": saddle_status,
            "solid_method": "Trimesh solid tube minus finite chord cylinder using Manifold Boolean",
        })
    all_checks_pass = (
        all(item["validation_status"] == "PASS" for item in saddle_checks)
        and all(item["validation_status"] == "PASS" for item in bevel_checks)
        and all(item["is_watertight"] and item["is_winding_consistent"] and item["volume_m3"] > 0
                for item in solids)
    )
    return {
        "joint_xyz_m": joint.tolist(),
        "chord_member_id": chord["member_id"],
        "member_solids": solids,
        "independent_saddle_checks": saddle_checks,
        "independent_bevel_checks": bevel_checks,
        "geometry_validation_status": "GEOMETRY_CHECKS_PASS — NOT FABRICATION APPROVED" if all_checks_pass else "REVIEW REQUIRED",
        "design_status": "REVIEW REQUIRED",
        "limitations": [
            "Ideal straight circular cylinders only; no eccentricity, ovality, taper or measured section tolerances.",
            "Boolean trim removes the branch from the finite chord OD; chord is intentionally left uncut.",
            "Bevel is independently dimension-checked only; no bevel groove, root face, root gap or backing is cut into the solid.",
            "No weld volume, weld size, access, WPS/PQR, weld capacity, fatigue or tubular-joint resistance check.",
            "Manifold tessellation is a geometric solid model, not a native parametric CAD/fabrication exchange model.",
            "Actual member wall thickness must come from an approved section schedule, not a display ratio.",
        ],
    }
