"""Sampled visualization mesh for ideal tubular jacket saddle joints.

The mesh is trimmed against connected ideal cylindrical member volumes. Bevel
and weld traces are geometric display guides only, not fabrication geometry.
"""
from __future__ import annotations

import math
import numpy as np

from engineering_validation.connection_geometry_3d import build_tubular_joint_intersections


def _basis(axis: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    reference = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(axis, reference))) > 0.95:
        reference = np.array([0.0, 1.0, 0.0])
    e1 = np.cross(axis, reference)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(axis, e1)


def _finite_cylinder_signed_distance(point: np.ndarray, start: np.ndarray,
                                      end: np.ndarray, radius: float) -> float:
    """Signed distance to a capped finite cylinder; negative means inside."""
    axis_vec = end - start
    length = float(np.linalg.norm(axis_vec))
    axis = axis_vec / length
    rel = point - start
    station = float(np.dot(rel, axis))
    radial = float(np.linalg.norm(rel - station * axis))
    q0 = radial - radius
    q1 = abs(station - length / 2.0) - length / 2.0
    outside = math.hypot(max(q0, 0.0), max(q1, 0.0))
    return outside + min(max(q0, q1), 0.0)


def _clip_triangle_mesh_against_cylinder(vertices: list, faces: list,
                                          start: np.ndarray, end: np.ndarray,
                                          radius: float) -> tuple[list, list]:
    """Clip triangle polygons to the outside of a finite peer cylinder.

    Edge/cylinder intersections are located by bisection on the signed-distance
    function, then each surviving polygon is fan-triangulated.
    """
    output_faces = []
    intersection_cache = {}
    distances = {}

    def signed(index):
        if index not in distances:
            distances[index] = _finite_cylinder_signed_distance(
                np.asarray(vertices[index], dtype=float), start, end, radius
            )
        return distances[index]

    def crossing(a, b):
        key = (min(a, b), max(a, b))
        if key in intersection_cache:
            return intersection_cache[key]
        pa = np.asarray(vertices[a], dtype=float)
        pb = np.asarray(vertices[b], dtype=float)
        da, db = signed(a), signed(b)
        lo, hi = 0.0, 1.0
        for _ in range(36):
            mid = (lo + hi) / 2.0
            pm = pa + mid * (pb - pa)
            dm = _finite_cylinder_signed_distance(pm, start, end, radius)
            if (dm >= 0.0) == (da >= 0.0):
                lo = mid
            else:
                hi = mid
        point = pa + ((lo + hi) / 2.0) * (pb - pa)
        index = len(vertices)
        vertices.append(point.tolist())
        intersection_cache[key] = index
        distances[index] = _finite_cylinder_signed_distance(point, start, end, radius)
        return index

    for face in faces:
        polygon = list(face)
        clipped = []
        for index, current in enumerate(polygon):
            previous = polygon[index - 1]
            prev_in = signed(previous) >= -1e-12
            curr_in = signed(current) >= -1e-12
            if curr_in:
                if not prev_in:
                    clipped.append(crossing(previous, current))
                clipped.append(current)
            elif prev_in:
                clipped.append(crossing(previous, current))
        # Remove consecutive duplicate indices caused by a vertex on boundary.
        compact = []
        for index in clipped:
            if not compact or compact[-1] != index:
                compact.append(index)
        if len(compact) > 1 and compact[0] == compact[-1]:
            compact.pop()
        for i in range(1, len(compact) - 1):
            tri = (compact[0], compact[i], compact[i + 1])
            if len(set(tri)) == 3:
                output_faces.append(tri)
    return vertices, output_faces


def trimmed_tubular_member_mesh(
    start_xyz_m, end_xyz_m, outer_diameter_m: float, wall_thickness_m: float,
    peer_cylinders: list[dict], axial_segments: int = 48,
    circumferential_segments: int = 96,
) -> dict:
    """Create hollow tube skin and omit facets inside peer cylinders.

    This is a resolution-dependent triangle-removal Boolean approximation.
    It creates open saddle boundaries but does not generate a watertight
    solid or exact CAD Boolean result.
    """
    start = np.asarray(start_xyz_m, dtype=float)
    end = np.asarray(end_xyz_m, dtype=float)
    if start.shape != (3,) or end.shape != (3,) or not np.all(np.isfinite([start, end])):
        raise ValueError("Tube endpoints must be finite 3D coordinates.")
    vector = end - start
    length = float(np.linalg.norm(vector))
    if length <= 1e-10:
        raise ValueError("Tube length must be positive.")
    if not math.isfinite(outer_diameter_m) or outer_diameter_m <= 0:
        raise ValueError("Outer diameter must be positive and finite.")
    if not math.isfinite(wall_thickness_m) or not (0 < wall_thickness_m < outer_diameter_m / 2):
        raise ValueError("Wall thickness must be positive and less than outer radius.")
    if axial_segments < 8 or circumferential_segments < 24:
        raise ValueError("Mesh resolution is too low.")
    axis = vector / length
    e1, e2 = _basis(axis)
    radii = (outer_diameter_m / 2.0, outer_diameter_m / 2.0 - wall_thickness_m)
    vertices = []
    faces = []
    angles = np.linspace(0, 2 * math.pi, circumferential_segments, endpoint=False)
    stations = np.linspace(0, length, axial_segments + 1)
    # Separate outer and inner cylindrical skins; saddle trim is applied to both.
    for radius in radii:
        base = len(vertices)
        for station in stations:
            center = start + station * axis
            for angle in angles:
                point = center + radius * (math.cos(angle) * e1 + math.sin(angle) * e2)
                vertices.append(point)
        for i in range(axial_segments):
            for j in range(circumferential_segments):
                jn = (j + 1) % circumferential_segments
                a = base + i * circumferential_segments + j
                b = base + i * circumferential_segments + jn
                c = base + (i + 1) * circumferential_segments + jn
                d = base + (i + 1) * circumferential_segments + j
                faces.extend(((a, b, c), (a, c, d)))
    vertices_list = np.asarray(vertices, dtype=float).tolist()
    faces_list = np.asarray(faces, dtype=int).tolist()
    original_face_count = len(faces_list)
    for peer in peer_cylinders:
        p0 = np.asarray(peer["start_xyz_m"], dtype=float)
        p1 = np.asarray(peer["end_xyz_m"], dtype=float)
        diameter = float(peer["diameter_m"])
        if p0.shape != (3,) or p1.shape != (3,) or not np.all(np.isfinite([p0, p1])):
            raise ValueError("Peer cylinder endpoints must be finite 3D coordinates.")
        if diameter <= 0 or np.linalg.norm(p1 - p0) <= 1e-10:
            raise ValueError("Peer cylinder diameter and length must be positive.")
        vertices_list, faces_list = _clip_triangle_mesh_against_cylinder(
            vertices_list, faces_list, p0, p1, diameter / 2.0
        )
    return {
        "vertices_xyz_m": vertices_list,
        "faces": faces_list,
        "outer_diameter_m": float(outer_diameter_m),
        "wall_thickness_m": float(wall_thickness_m),
        "axial_segments": int(axial_segments),
        "circumferential_segments": int(circumferential_segments),
        "removed_triangle_count": int(max(0, original_face_count - len(faces_list))),
        "generated_face_count": len(faces_list),
        "trim_method": "triangle polygon clipping with bisection at finite-cylinder surface intersections",
        "visualization_only": True,
    }


def build_tubular_joint_detail(
    joint_xyz_m: tuple[float, float, float],
    members: list[dict],
    bevel_angle_deg: float = 35.0,
    circumferential_samples: int = 180,
) -> dict:
    """Build trimmed tube meshes plus saddle, bevel-guide and weld-guide curves."""
    if not math.isfinite(bevel_angle_deg) or not (0.0 < bevel_angle_deg < 80.0):
        raise ValueError("Bevel angle must be between 0 and 80 degrees.")
    intersections = build_tubular_joint_intersections(
        joint_xyz_m, members, circumferential_samples=circumferential_samples
    )
    joint = np.asarray(joint_xyz_m, dtype=float)
    meshes = []
    for member in members:
        start = np.asarray(member["start_xyz_m"], dtype=float)
        end = np.asarray(member["end_xyz_m"], dtype=float)
        joint_at_start = np.linalg.norm(start - joint) <= 1e-7
        if not joint_at_start and np.linalg.norm(end - joint) > 1e-7:
            raise ValueError(f"Member {member['member_id']} is not incident to selected joint.")
        peers = [p for p in members if p["member_id"] != member["member_id"]]
        mesh = trimmed_tubular_member_mesh(
            start, end, float(member["diameter_m"]),
            float(member.get("wall_thickness_m", member["diameter_m"] * 0.08)),
            peers,
        )
        mesh["member_id"] = member["member_id"]
        meshes.append(mesh)

    detail_curves = []
    for curve in intersections["intersection_curves"]:
        branch = next(m for m in members if m["member_id"] == curve["branch_member_id"])
        thickness = float(branch.get("wall_thickness_m", branch["diameter_m"] * 0.08))
        bevel_width = thickness / math.tan(math.radians(bevel_angle_deg))
        points = np.asarray(curve["points_xyz_m"], dtype=float)
        branch_start = np.asarray(branch["start_xyz_m"], dtype=float)
        branch_end = np.asarray(branch["end_xyz_m"], dtype=float)
        joint = np.asarray(joint_xyz_m, dtype=float)
        far = branch_end if np.linalg.norm(branch_start - joint) <= 1e-7 else branch_start
        axis = far - joint
        axis /= np.linalg.norm(axis)
        # A second guide curve offset axially along the branch surface. This
        # visualizes nominal bevel land/width; it is not a machined bevel face.
        bevel_points = (points + bevel_width * axis).tolist()
        band_vertices = points.tolist() + bevel_points
        count = len(points)
        band_faces = []
        for index in range(count):
            nxt = (index + 1) % count
            band_faces.extend(([index, nxt, count + nxt], [index, count + nxt, count + index]))
        detail_curves.append({
            **curve,
            "saddle_weld_path_xyz_m": curve["points_xyz_m"],
            "bevel_guide_xyz_m": bevel_points,
            "bevel_band_vertices_xyz_m": band_vertices,
            "bevel_band_faces": band_faces,
            "nominal_wall_thickness_m": thickness,
            "nominal_bevel_angle_deg": float(bevel_angle_deg),
            "nominal_bevel_width_m": float(bevel_width),
            "weld_path_status": "GEOMETRIC GUIDE ONLY — weld size/design not checked",
        })
    return {
        "joint_xyz_m": list(map(float, joint)),
        "chord_member_id": intersections["chord_member_id"],
        "member_meshes": meshes,
        "joint_curves": detail_curves,
        "mesh_status": "SAMPLED TRIMMED VISUALIZATION — NOT CAD/FABRICATION READY",
        "design_status": "REVIEW REQUIRED",
        "limitations": [
            "Triangle polygon clipping with edge bisection approximates a Boolean cut; accuracy depends on mesh resolution.",
            "No watertight shell, exact intersection trimming or solid CAD Boolean is produced.",
            "Bevel is an offset guide, not a modeled groove or qualified weld preparation.",
            "Weld trace is the ideal saddle intersection; no weld throat, size, access or capacity check is made.",
            "No local tubular joint strength, punching shear, chord plastification or fatigue check is made.",
        ],
    }
