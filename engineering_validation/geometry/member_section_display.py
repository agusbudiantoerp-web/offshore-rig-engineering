"""Lightweight display mesh generation for assigned structural member sections.

Meshes are for geometry visualization only; they are not fabrication solids or FEM meshes.
"""
from __future__ import annotations

import math
import numpy as np


def member_section_mesh(member: dict, start_xyz, end_xyz, segments: int = 24) -> dict:
    """Return triangulated hollow PIPE or rectangular hollow-section surface mesh."""
    start = np.asarray(start_xyz, dtype=float)
    end = np.asarray(end_xyz, dtype=float)
    delta = end - start
    length = float(np.linalg.norm(delta))
    if start.shape != (3,) or end.shape != (3,) or not np.isfinite(start).all() or not np.isfinite(end).all():
        raise ValueError("Member endpoints must be finite 3D coordinates.")
    if not math.isfinite(length) or length <= 1e-12:
        raise ValueError("Cannot display a zero-length member.")
    shape = str(member.get("section_shape", "")).upper()
    wall = float(member.get("wall_thickness_m", 0.0))
    if not math.isfinite(wall) or wall <= 0:
        raise ValueError("Section wall thickness must be positive.")
    if shape == "PIPE":
        outer = float(member.get("outer_diameter_m", 0.0)) / 2.0
        if not math.isfinite(outer) or outer <= wall:
            raise ValueError("PIPE display requires OD greater than twice wall thickness.")
        count = max(12, int(segments))
        angles = np.linspace(0.0, 2.0 * math.pi, count, endpoint=False)
        outer_ring = [(outer * math.cos(a), outer * math.sin(a)) for a in angles]
        inner_radius = outer - wall
        inner_ring = [(inner_radius * math.cos(a), inner_radius * math.sin(a)) for a in angles]
    elif shape in ("BOX", "RHS", "SHS"):
        width = float(member.get("section_width_m", 0.0))
        depth = float(member.get("section_depth_m", 0.0))
        if not all(math.isfinite(v) for v in (width, depth)) or min(width, depth) <= 2 * wall:
            raise ValueError("BOX/RHS/SHS display requires both outer dimensions greater than twice wall thickness.")
        outer_ring = [(-width/2, -depth/2), (width/2, -depth/2),
                      (width/2, depth/2), (-width/2, depth/2)]
        inner_ring = [(-width/2+wall, -depth/2+wall), (width/2-wall, -depth/2+wall),
                      (width/2-wall, depth/2-wall), (-width/2+wall, depth/2-wall)]
        count = 4
    else:
        raise ValueError(f"Unsupported display section shape: {shape!r}.")

    ex = delta / length
    ref_name = str(member.get("local_y_reference", "GLOBAL_Z")).upper()
    refs = {"GLOBAL_X": np.array([1., 0., 0.]), "GLOBAL_Y": np.array([0., 1., 0.]),
            "GLOBAL_Z": np.array([0., 0., 1.])}
    ref = refs.get(ref_name, refs["GLOBAL_Z"])
    ey = ref - np.dot(ref, ex) * ex
    if np.linalg.norm(ey) <= 1e-10:
        ref = refs["GLOBAL_Y"] if abs(ex[1]) < 0.9 else refs["GLOBAL_X"]
        ey = ref - np.dot(ref, ex) * ex
    ey /= np.linalg.norm(ey)
    ez = np.cross(ex, ey)
    roll = math.radians(float(member.get("section_roll_deg", 0.0)))
    ey, ez = math.cos(roll)*ey + math.sin(roll)*ez, -math.sin(roll)*ey + math.cos(roll)*ez

    vertices = []
    for origin, ring in ((start, outer_ring), (end, outer_ring), (start, inner_ring), (end, inner_ring)):
        for y, z in ring:
            point = origin + y*ey + z*ez
            vertices.append(point.tolist())
    i_faces, j_faces, k_faces = [], [], []
    def quad(a, b, c, d):
        i_faces.extend((a, a)); j_faces.extend((b, c)); k_faces.extend((c, d))
    # Outer and inner longitudinal walls, plus annular end faces.
    for q in range(count):
        nxt = (q + 1) % count
        quad(q, nxt, count+nxt, count+q)
        quad(2*count+q, 3*count+q, 3*count+nxt, 2*count+nxt)
        quad(q, 2*count+q, 2*count+nxt, nxt)
        quad(count+q, count+nxt, 3*count+nxt, 3*count+q)
    return {"x": [v[0] for v in vertices], "y": [v[1] for v in vertices],
            "z": [v[2] for v in vertices], "i": i_faces, "j": j_faces, "k": k_faces,
            "section_shape": shape, "length_m": length}
