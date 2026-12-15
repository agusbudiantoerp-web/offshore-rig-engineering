"""Parametric four-leg jacket reference geometry (illustrative only).

Coordinates are metres; z=0 is still water level and z=-water_depth is seabed.
No project-specific geometry or member sizing is implied by the defaults.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class Node:
    id: str
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class Member:
    id: str
    start: str
    end: str
    kind: str
    diameter_m: float


@dataclass(frozen=True)
class JacketReferenceModel:
    water_depth_m: float
    bay_elevations_m: tuple[float, ...]
    leg_spacing_m: float
    leg_diameter_m: float
    brace_diameter_m: float
    nodes: tuple[Node, ...]
    members: tuple[Member, ...]
    model_class: str = "ILLUSTRATIVE_REFERENCE_ONLY"

    def validate(self) -> None:
        if self.water_depth_m <= 0 or self.leg_spacing_m <= 0:
            raise ValueError("water depth and leg spacing must be positive.")
        if self.leg_diameter_m <= 0 or self.brace_diameter_m <= 0:
            raise ValueError("member diameters must be positive.")
        if len(set(self.bay_elevations_m)) != len(self.bay_elevations_m):
            raise ValueError("bay elevations must be unique.")
        if tuple(sorted(self.bay_elevations_m)) != self.bay_elevations_m:
            raise ValueError("bay elevations must be strictly increasing.")
        if self.bay_elevations_m[0] != -self.water_depth_m or self.bay_elevations_m[-1] != 0.0:
            raise ValueError("elevations must span seabed (-water_depth) to SWL (0).")
        node_ids = [n.id for n in self.nodes]
        member_ids = [m.id for m in self.members]
        if len(node_ids) != len(set(node_ids)) or len(member_ids) != len(set(member_ids)):
            raise ValueError("node and member identifiers must be unique.")
        known = set(node_ids)
        for member in self.members:
            if member.start not in known or member.end not in known:
                raise ValueError(f"member {member.id} references an unknown node.")
            if member.start == member.end or member.diameter_m <= 0:
                raise ValueError(f"member {member.id} has invalid connectivity or diameter.")

    def as_dict(self) -> dict:
        return {
            "model_class": self.model_class,
            "units": {"length": "m", "diameter": "m"},
            "water_depth_m": self.water_depth_m,
            "nodes": [asdict(n) for n in self.nodes],
            "members": [asdict(m) for m in self.members],
            "validation_scope": "geometry and connectivity only; not a design verification",
        }


def build_four_leg_jacket_reference(
    *, water_depth_m: float = 61.0, leg_spacing_m: float = 30.0,
    bay_count: int = 3, leg_diameter_m: float = 1.8,
    brace_diameter_m: float = 0.9,
) -> JacketReferenceModel:
    """Build a symmetric four-leg jacket with perimeter horizontals and X braces.

    Defaults are generic software demonstration values, not taken from a project.
    Each bay has four perimeter horizontals and two diagonals on each of four faces.
    """
    values = (water_depth_m, leg_spacing_m, leg_diameter_m, brace_diameter_m)
    if any(v <= 0 for v in values):
        raise ValueError("all dimensions must be positive.")
    if not isinstance(bay_count, int) or bay_count < 1:
        raise ValueError("bay_count must be a positive integer.")
    elevations = tuple(-water_depth_m + water_depth_m * i / bay_count
                       for i in range(bay_count + 1))
    half = leg_spacing_m / 2.0
    corners = (("SW", -half, -half), ("SE", half, -half),
               ("NE", half, half), ("NW", -half, half))
    nodes: list[Node] = []
    lookup: dict[tuple[str, int], str] = {}
    for level, z in enumerate(elevations):
        for corner, x, y in corners:
            node_id = f"{corner}_L{level}"
            nodes.append(Node(node_id, x, y, z))
            lookup[(corner, level)] = node_id

    members: list[Member] = []
    # Continuous vertical legs, one segment per bay.
    for corner, _, _ in corners:
        for level in range(bay_count):
            members.append(Member(
                f"LEG_{corner}_{level+1}", lookup[(corner, level)],
                lookup[(corner, level+1)], "LEG", leg_diameter_m))

    # Perimeter horizontals at every elevation.
    for level in range(bay_count + 1):
        for i, (corner, _, _) in enumerate(corners):
            next_corner = corners[(i + 1) % 4][0]
            members.append(Member(
                f"HORIZ_{level}_{corner}_{next_corner}",
                lookup[(corner, level)], lookup[(next_corner, level)],
                "HORIZONTAL", brace_diameter_m))

    # X bracing on each face of every bay.
    for level in range(bay_count):
        for i, (corner, _, _) in enumerate(corners):
            next_corner = corners[(i + 1) % 4][0]
            a0, a1 = lookup[(corner, level)], lookup[(corner, level+1)]
            b0, b1 = lookup[(next_corner, level)], lookup[(next_corner, level+1)]
            members.append(Member(f"X_{level}_{corner}_{next_corner}_A", a0, b1,
                                  "DIAGONAL", brace_diameter_m))
            members.append(Member(f"X_{level}_{corner}_{next_corner}_B", b0, a1,
                                  "DIAGONAL", brace_diameter_m))

    model = JacketReferenceModel(
        water_depth_m, elevations, leg_spacing_m, leg_diameter_m,
        brace_diameter_m, tuple(nodes), tuple(members))
    model.validate()
    return model
