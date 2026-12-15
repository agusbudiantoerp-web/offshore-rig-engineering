"""Visualization-only hollow tubular mesh for offshore members.

Wall thickness is an explicit display assumption; it is not structural section data.
"""
from __future__ import annotations

import math
import numpy as np


def hollow_tube_mesh(start, end, outer_diameter_m: float, wall_thickness_m: float,
                     circumferential_segments: int = 20) -> dict:
    """Return a closed hollow-cylinder triangle mesh aligned from start to end."""
    p0 = np.asarray(start, dtype=float)
    p1 = np.asarray(end, dtype=float)
    if p0.shape != (3,) or p1.shape != (3,) or not np.all(np.isfinite([p0, p1])):
        raise ValueError("start and end must be finite 3D coordinates.")
    axis = p1 - p0
    length = float(np.linalg.norm(axis))
    if length <= 0.0:
        raise ValueError("member length must be positive.")
    if not math.isfinite(outer_diameter_m) or outer_diameter_m <= 0.0:
        raise ValueError("outer diameter must be positive and finite.")
    if not math.isfinite(wall_thickness_m) or not (0.0 < wall_thickness_m < outer_diameter_m / 2.0):
        raise ValueError("wall thickness must be positive and smaller than outer radius.")
    if isinstance(circumferential_segments, bool) or not isinstance(circumferential_segments, int) or circumferential_segments < 8:
        raise ValueError("circumferential_segments must be an integer >= 8.")

    e1 = axis / length
    reference = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(e1, reference))) > 0.95:
        reference = np.array([0.0, 1.0, 0.0])
    e2 = np.cross(e1, reference)
    e2 /= np.linalg.norm(e2)
    e3 = np.cross(e1, e2)
    angles = np.linspace(0.0, 2.0 * math.pi, circumferential_segments, endpoint=False)
    outer_r = outer_diameter_m / 2.0
    inner_r = outer_r - wall_thickness_m
    vertices = []
    # Four rings: outer start/end, inner start/end.
    for center, radius in ((p0, outer_r), (p1, outer_r), (p0, inner_r), (p1, inner_r)):
        for angle in angles:
            point = center + radius * (math.cos(angle) * e2 + math.sin(angle) * e3)
            vertices.append(point)
    faces = []

    def quad(a, b, c, d):
        faces.extend(((a, b, c), (a, c, d)))

    n = circumferential_segments
    for j in range(n):
        k = (j + 1) % n
        # Outer skin, inner bore (opposite winding), and annular end faces.
        quad(j, k, n + k, n + j)
        quad(2*n + j, 3*n + j, 3*n + k, 2*n + k)
        quad(j, 2*n + j, 2*n + k, k)
        quad(n + j, n + k, 3*n + k, 3*n + j)
    vertices = np.asarray(vertices, dtype=float)
    faces = np.asarray(faces, dtype=int)
    return {
        "x": vertices[:, 0].tolist(), "y": vertices[:, 1].tolist(),
        "z": vertices[:, 2].tolist(),
        "i": faces[:, 0].tolist(), "j": faces[:, 1].tolist(),
        "k": faces[:, 2].tolist(),
        "inner_diameter_m": 2.0 * inner_r,
        "outer_diameter_m": outer_diameter_m,
        "wall_thickness_m": wall_thickness_m,
    }
