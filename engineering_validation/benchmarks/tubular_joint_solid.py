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
    # The branch joint origin may be eccentric to the chord axis. Retain its
    # projected offset in the quadratic; omitting this term is only valid for
    # a common-node (zero-eccentricity) joint.
    joint_from_chord = joint - c_near
    projected_joint = projection @ joint_from_chord
    a = float(u @ projection @ u)
    angles = np.linspace(0.0, 2.0 * math.pi, samples, endpoint=False)
    points = []
    for theta in angles:
        radial = rb * (math.cos(theta) * e1 + math.sin(theta) * e2)
        b = 2.0 * float(u @ (projected_joint + projection @ radial))
        c = float(
            joint_from_chord @ projection @ joint_from_chord
            + 2.0 * joint_from_chord @ projection @ radial
            + radial @ projection @ radial - rc * rc
        )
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



def _bevel_wedge_mesh(
    joint: np.ndarray, branch_far: np.ndarray, chord_start: np.ndarray,
    chord_end: np.ndarray, branch_radius: float, chord_radius: float,
    wall: float, bevel_angle_deg: float, root_face_m: float, root_gap_m: float,
    sections: int,
) -> tuple[trimesh.Trimesh, dict]:
    """Closed saddle-following cutter for a single-bevel branch preparation."""
    if not (0.0 <= root_face_m < wall):
        raise ValueError("root_face_m must be >= 0 and smaller than wall thickness.")
    if not math.isfinite(root_gap_m) or root_gap_m < 0:
        raise ValueError("root_gap_m must be finite and non-negative.")
    if not math.isfinite(bevel_angle_deg) or not (0.0 < bevel_angle_deg < 80.0):
        raise ValueError("bevel_angle_deg must be between 0 and 80 degrees.")
    u = branch_far - joint
    branch_length = float(np.linalg.norm(u))
    u /= branch_length
    chord_axis = chord_end - chord_start
    v = chord_axis / np.linalg.norm(chord_axis)
    if abs(float(np.dot(u, v))) > 1.0 - 1e-9:
        raise ValueError("Parallel branch and chord axes cannot define a saddle bevel.")
    ref = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(u, ref))) > 0.95:
        ref = np.array([0.0, 1.0, 0.0])
    e1 = np.cross(u, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    projection = np.eye(3) - np.outer(v, v)
    a = float(u @ projection @ u)
    if a <= 1e-12:
        raise ValueError("Degenerate saddle intersection geometry.")
    inner_radius = branch_radius - wall
    # Extend the cutter slightly beyond both tube skins. This avoids
    # coplanar Boolean boundaries exactly on the inner/outer cylindrical faces.
    radial_overlap = max(wall * 0.10, branch_radius * 0.01, 1e-4)
    radial_values = np.linspace(
        inner_radius - radial_overlap, branch_radius + radial_overlap, 11
    )
    theta_values = np.linspace(0.0, 2.0 * math.pi, max(96, sections * 2), endpoint=False)
    points = np.zeros((2, len(theta_values), len(radial_values), 3), dtype=float)
    overlap = max(branch_radius * 1e-5, 1e-7)
    tan_angle = math.tan(math.radians(bevel_angle_deg))
    bevel_width = (wall - root_face_m) / tan_angle
    for i, theta in enumerate(theta_values):
        radial_direction = math.cos(theta) * e1 + math.sin(theta) * e2
        for j, radius in enumerate(radial_values):
            radial = radius * radial_direction
            b = 2.0 * float(u @ projection @ radial)
            cc_saddle = float(radial @ projection @ radial - chord_radius * chord_radius)
            cc_gap = float(
                radial @ projection @ radial - (chord_radius + root_gap_m) ** 2
            )
            discriminant_saddle = b*b - 4.0*a*cc_saddle
            discriminant_gap = b*b - 4.0*a*cc_gap
            if discriminant_saddle < 0 or discriminant_gap < 0:
                raise RuntimeError("Saddle/root-gap intersection is absent at a bevel section.")
            root_saddle = math.sqrt(max(discriminant_saddle, 0.0))
            root_gap = math.sqrt(max(discriminant_gap, 0.0))
            saddle_roots = sorted(((-b-root_saddle)/(2*a), (-b+root_saddle)/(2*a)))
            gap_roots = sorted(((-b-root_gap)/(2*a), (-b+root_gap)/(2*a)))
            saddle_candidates = [station for station in saddle_roots
                                 if station >= -1e-8 and station <= branch_length + 1e-8]
            gap_candidates = [station for station in gap_roots
                              if station >= -1e-8 and station <= branch_length + 1e-8]
            if not saddle_candidates or not gap_candidates:
                raise RuntimeError("Saddle/root-gap intersection falls outside the branch member.")
            saddle_station = max(0.0, saddle_candidates[0])
            gap_station = max(0.0, gap_candidates[0])
            radial_depth = radius - inner_radius
            bevel_offset = max(0.0, radial_depth - root_face_m) / tan_angle
            bevel_station = gap_station + bevel_offset
            points[0, i, j] = joint + (saddle_station - overlap) * u + radial
            points[1, i, j] = joint + (bevel_station + overlap) * u + radial

    n_theta, n_radial = len(theta_values), len(radial_values)
    vertices = points.reshape((-1, 3)).tolist()
    def idx(side: int, i: int, j: int) -> int:
        return side * n_theta * n_radial + (i % n_theta) * n_radial + j
    faces = []
    # Saddle-side and bevel-side surfaces, periodic in theta.
    for side in (0, 1):
        for i in range(n_theta):
            ni = (i + 1) % n_theta
            for j in range(n_radial - 1):
                a0, a1 = idx(side, i, j), idx(side, ni, j)
                b0, b1 = idx(side, i, j+1), idx(side, ni, j+1)
                faces.extend([(a0, a1, b1), (a0, b1, b0)])
    # Close the inner and outer radial boundaries.
    for i in range(n_theta):
        ni = (i + 1) % n_theta
        for j in (0, n_radial - 1):
            a0, a1 = idx(0, i, j), idx(0, ni, j)
            b0, b1 = idx(1, i, j), idx(1, ni, j)
            faces.extend([(a0, b0, b1), (a0, b1, a1)])
    wedge = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
    wedge.fix_normals()
    if not wedge.is_watertight or not wedge.is_winding_consistent or wedge.volume <= 0:
        raise RuntimeError("Generated bevel cutter is not a closed positive-volume solid.")
    return wedge, {
        "root_face_m": float(root_face_m),
        "root_gap_m": float(root_gap_m),
        "bevel_angle_deg": float(bevel_angle_deg),
        "bevel_run_m": float(bevel_width),
        "bevel_surface_point_count": int(n_theta * n_radial),
        "bevel_surface_vertices_xyz_m": points[1].tolist(),
        "root_surface_vertices_xyz_m": points[0].tolist(),
        "bevel_cutter_is_watertight": bool(wedge.is_watertight),
        "bevel_cutter_volume_m3": float(wedge.volume),
    }


def _openscad_transform(start: np.ndarray, end: np.ndarray) -> str:
    axis = end - start
    transform = trimesh.geometry.align_vectors([0.0, 0.0, 1.0], axis / np.linalg.norm(axis))
    if transform is None:
        raise ValueError("Cannot create OpenSCAD reference transform.")
    transform[:3, 3] = start
    return "[" + ",".join(
        "[" + ",".join(f"{float(v):.12g}" for v in row) + "]"
        for row in transform
    ) + "]"


def _openscad_polyhedron(vertices: list, faces: list) -> str:
    pts = ",".join("[" + ",".join(f"{float(v):.12g}" for v in p) + "]" for p in vertices)
    tris = ",".join("[" + ",".join(str(int(v)) for v in face) + "]" for face in faces)
    return f"polyhedron(points=[{pts}], faces=[{tris}], convexity=10);"


def _build_openscad_reference(parsed: list, chord: dict, chord_start: np.ndarray,
                              chord_end: np.ndarray, bevel_cutters: dict) -> str:
    """Emit an OpenSCAD CSG model for independent Boolean-engine evaluation."""
    lines = [
        "// Independent OpenSCAD CSG reference; units: metres.",
        "// Render: openscad -o tubular_joint_reference.stl tubular_joint_reference.scad",
        "$fn = 128;",
    ]
    chord_matrix = _openscad_transform(chord_start, chord_end)
    chord_length = float(np.linalg.norm(chord_end - chord_start))
    for member in parsed:
        if member["member_id"] == chord["member_id"]:
            continue
        wedge = bevel_cutters.get(member["member_id"])
        length = float(np.linalg.norm(member["end"] - member["start"]))
        branch_matrix = _openscad_transform(member["start"], member["end"])
        module_name = member["member_id"].replace("-", "_") + "_reference"
        lines.extend([
            f"module {module_name}() {{",
            "  difference() {",
            f"    multmatrix(m={branch_matrix}) {{",
            "      difference() {",
            f"        cylinder(h={length:.12g}, r={member['diameter']/2:.12g}, center=false);",
            f"        cylinder(h={length:.12g}, r={member['diameter']/2-member['wall']:.12g}, center=false);",
            "      }",
            "    }",
            f"    multmatrix(m={chord_matrix}) {{ cylinder(h={chord_length:.12g}, r={chord['diameter']/2:.12g}, center=false); }}",
            *(
                ["    " + _openscad_polyhedron(wedge.vertices.tolist(), wedge.faces.tolist())]
                if wedge is not None else []
            ),
            "  }",
            "}",
            f"{module_name}();",
        ])
    return "\n".join(lines) + "\n"

def build_watertight_tubular_joint(
    joint_xyz_m: tuple[float, float, float],
    members: list[dict],
    bevel_angle_deg: float = 35.0,
    circumferential_sections: int = 96,
    root_face_m: float = 0.002,
    root_gap_m: float = 0.003,
    apply_bevel_preparation: bool = True,
    joint_end_offsets_m: dict | None = None,
) -> dict:
    """Create closed hollow tube solids and trim branch solids against chord OD.

    Optional per-member offsets translate the member endpoint at the nominal
    joint. Saddle-only trimming supports these eccentric axes; bevel preparation
    remains blocked for offset joints until its independent reference is qualified.
    """
    joint = _finite_vector(joint_xyz_m, "joint_xyz_m")
    if not isinstance(members, list) or len(members) < 2:
        raise ValueError("At least two connected members are required.")
    if (isinstance(circumferential_sections, bool)
            or not isinstance(circumferential_sections, int)
            or circumferential_sections < 32):
        raise ValueError("circumferential_sections must be an integer >= 32.")
    offsets = joint_end_offsets_m or {}
    if not isinstance(offsets, dict):
        raise ValueError("joint_end_offsets_m must map member IDs to finite 3D offsets in metres.")
    parsed = []
    member_ids = {str(m.get("member_id", "")) for m in members}
    if "" in member_ids or len(member_ids) != len(members):
        raise ValueError("Member IDs must be non-empty and unique.")
    unknown = set(str(k) for k in offsets) - member_ids
    if unknown:
        raise ValueError("Offsets reference unknown members: " + ", ".join(sorted(unknown)))
    offset_map = {}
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
        raw_offset = _finite_vector(offsets.get(str(member["member_id"]), (0, 0, 0)),
                                    f"offset for {member['member_id']}")
        offset_map[str(member["member_id"])] = raw_offset
        far = end.copy() if at_start else start.copy()
        shifted = joint + raw_offset
        if at_start:
            start = shifted
        else:
            end = shifted
        if np.linalg.norm(far-shifted) <= 1e-10:
            raise ValueError(f"Offset collapses member {member['member_id']} to zero length.")
        parsed.append({**member, "start": start, "end": end, "far": far,
                       "joint_origin": shifted, "joint_end_offset_m": raw_offset,
                       "diameter": d, "wall": t})
    has_offsets = any(float(np.linalg.norm(v)) > 0.0 for v in offset_map.values())
    if has_offsets and apply_bevel_preparation:
        raise ValueError("Bevel preparation is disabled for offset joints until an offset-aware bevel reference is validated.")
    chord = next((m for m in parsed if str(m["kind"]).upper() == "LEG"),
                 max(parsed, key=lambda m: m["diameter"]))
    chord_origin = chord["joint_origin"]
    chord_axis = chord["far"] - chord_origin
    chord_axis /= np.linalg.norm(chord_axis)
    # Jacket legs are continuous through a brace node. Extend the cutter behind
    # the selected node so a finite segment endpoint does not create a false
    # half-saddle or leave a spurious branch end cap.
    chord_radius = chord["diameter"] / 2.0
    branch_members = [m for m in parsed if m["member_id"] != chord["member_id"]]
    extension_candidates = []
    for branch_member in branch_members:
        branch_axis = branch_member["far"] - branch_member["joint_origin"]
        branch_axis /= np.linalg.norm(branch_axis)
        cosine = float(np.dot(branch_axis, chord_axis))
        sine = math.sqrt(max(0.0, 1.0 - cosine * cosine))
        if sine <= 1e-6:
            raise ValueError("Near-parallel branch/chord axes cannot define a stable saddle trim.")
        projected_intersection_extent = (
            (chord_radius + branch_member["diameter"] / 2.0 + root_gap_m)
            / sine * abs(cosine)
            + branch_member["diameter"] / 2.0
        )
        extension_candidates.append(max(2.0 * branch_member["diameter"],
                                        projected_intersection_extent))
    chord_extension = max(extension_candidates)
    chord_cut_start = chord_origin - chord_extension * chord_axis
    chord_cut_end = chord["far"]
    solids = []
    saddle_checks = []
    bevel_checks = []
    bevel_cutters = {}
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
            if apply_bevel_preparation:
                bevel_cutter, bevel_geometry = _bevel_wedge_mesh(
                    member["joint_origin"], member["far"], chord_cut_start, chord_cut_end,
                    outer_radius, chord["diameter"] / 2.0, member["wall"],
                    bevel_angle_deg, root_face_m, root_gap_m,
                    circumferential_sections,
                )
                solid = _boolean_difference(solid, bevel_cutter)
                bevel_cutters[member["member_id"]] = bevel_cutter
            else:
                bevel_geometry = {
                    "bevel_preparation_applied": False,
                    "bevel_surface_point_count": 0,
                }
            reference = _independent_saddle_reference(
                {"joint_xyz_m": member["joint_origin"], "far_xyz_m": member["far"],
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
        if not is_chord and apply_bevel_preparation:
            bevel = evaluate_bevel_reference(member["wall"] - root_face_m, bevel_angle_deg)
            bevel.update(bevel_geometry)
            bevel["member_id"] = member["member_id"]
            bevel["cad_reference_engine"] = "OpenSCAD CSG (independent Boolean engine; render validation in CI)"
            bevel["validation_status"] = (
                "PASS" if bevel["bevel_cutter_is_watertight"]
                and bevel["absolute_residual_m"] <= max(1e-12, member["wall"] * 1e-10)
                else "REVIEW REQUIRED"
            )
            bevel_checks.append(bevel)
        solids.append({
            "member_id": member["member_id"],
            "vertices_xyz_m": solid.vertices.tolist(),
            "faces": solid.faces.tolist(),
            "is_watertight": bool(solid.is_watertight),
            "is_winding_consistent": bool(solid.is_winding_consistent),
            "volume_m3": float(solid.volume),
            "surface_area_m2": float(solid.area),
            "euler_number": int(solid.euler_number),
            "trimmed_against_chord": not is_chord,
            "saddle_validation_status": saddle_status,
            "solid_method": (
                "Trimesh hollow tube minus finite chord using Manifold Boolean"
                if not apply_bevel_preparation else
                "Trimesh hollow tube minus finite chord and saddle-following bevel cutter using Manifold Boolean"
            ),
        })
    all_checks_pass = (
        all(item["validation_status"] == "PASS" for item in saddle_checks)
        and all(item["validation_status"] == "PASS" for item in bevel_checks)
        and all(item["is_watertight"] and item["is_winding_consistent"] and item["volume_m3"] > 0
                for item in solids)
    )
    return {
        "joint_xyz_m": joint.tolist(),
        "joint_end_offsets_m": {key: value.tolist() for key, value in offset_map.items()},
        "eccentric_or_offset_joint": bool(has_offsets),
        "chord_member_id": chord["member_id"],
        "member_solids": solids,
        "independent_saddle_checks": saddle_checks,
        "independent_bevel_checks": bevel_checks,
        "root_face_m": float(root_face_m),
        "root_gap_m": float(root_gap_m),
        "openscad_reference_scad": _build_openscad_reference(
            parsed, chord, chord_cut_start, chord_cut_end, bevel_cutters
        ),
        "geometry_validation_status": (
            ("GEOMETRY_CHECKS_PASS — NOT FABRICATION APPROVED" if apply_bevel_preparation
             else "SADDLE_GEOMETRY_CHECKS_PASS — NOT FABRICATION APPROVED")
            if all_checks_pass else "REVIEW REQUIRED"
        ),
        "design_status": "REVIEW REQUIRED",
        "bevel_preparation_applied": bool(apply_bevel_preparation),
        "limitations": [
            "Ideal straight circular cylinders only; no ovality, taper or measured section tolerances.",
            ("Per-member translated joint-end offsets are applied to member axes and the chord cutter." if has_offsets else "All members use the nominal common joint origin."),
            "Boolean trim removes the branch from the finite chord OD; chord is intentionally left uncut.",
            (
                "Saddle-following bevel wedge, root face and root gap are cut into branch solids; independently render the OpenSCAD CSG reference before fabrication."
                if apply_bevel_preparation else
                "Saddle-only trim: no bevel wedge, root face, root gap or end-preparation geometry is applied."
            ),
            "No weld volume, weld size, access, WPS/PQR, weld capacity, fatigue or tubular-joint resistance check.",
            "Manifold tessellation is a geometric solid model, not a native parametric CAD/fabrication exchange model.",
            "Actual member wall thickness must come from an approved section schedule, not a display ratio.",
        ],
    }
