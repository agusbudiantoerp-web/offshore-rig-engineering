"""Vector SVG arrangement drawing for a selected structural sub-assembly.

The sheet is a centreline-only orthographic arrangement drawing. It is not a
fabrication detail, cut-length drawing, weld map, or IFC deliverable.
"""
from __future__ import annotations

import math
import re
from html import escape


def _number(value: object, label: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be finite.") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite.")
    return result


def _safe_text(value: object) -> str:
    return escape(str(value), quote=True)


def generate_subassembly_arrangement_svg(
    joints: list[dict],
    members: list[dict],
    assembly_id: str,
    assignments: dict[str, str],
    *,
    project_name: str = "OFFSHORE STRUCTURE",
    drawing_number: str = "FAB-SUB-001",
    revision: str = "A",
    units: str = "m",
) -> str:
    """Generate a three-view (front/side/plan) vector arrangement sheet."""
    if units != "m":
        raise ValueError("Only metre units are currently supported.")
    if not str(assembly_id).strip():
        raise ValueError("Assembly ID is required.")
    joint_map = {str(j.get("joint_id", "")): j for j in joints}
    if len(joint_map) != len(joints) or "" in joint_map:
        raise ValueError("Joint IDs must be non-empty and unique.")
    selected = [m for m in members if assignments.get(str(m.get("member_id", ""))) == assembly_id]
    if not selected:
        raise ValueError(f"Assembly {assembly_id} contains no assigned members.")
    used_joint_ids = set()
    for member in selected:
        a, b = str(member.get("start_joint", "")), str(member.get("end_joint", ""))
        if a not in joint_map or b not in joint_map:
            raise ValueError(f"Member {member.get('member_id')} references an unknown endpoint.")
        used_joint_ids.update((a, b))
    coords = {}
    for jid in used_joint_ids:
        row = joint_map[jid]
        coords[jid] = tuple(_number(row[k], f"Joint {jid} coordinate {k}") for k in ("x_m", "y_m", "z_m"))
    if len(coords) < 2:
        raise ValueError("Assembly must contain at least two distinct joints.")
    xyz = list(coords.values())
    extents = [max(p[i] for p in xyz) - min(p[i] for p in xyz) for i in range(3)]

    width, height = 1200, 1040
    views = [
        {"name": "FRONT ELEVATION · X-Z", "axes": (0, 2), "box": (55, 105, 520, 300)},
        {"name": "SIDE ELEVATION · Y-Z", "axes": (1, 2), "box": (625, 105, 520, 300)},
        {"name": "PLAN · X-Y", "axes": (0, 1), "box": (55, 475, 520, 270)},
    ]
    pieces = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="1200" height="1040" fill="#ffffff"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#172b3a}.title{font-size:22px;font-weight:bold}.subtitle{font-size:12px}.viewtitle{font-size:14px;font-weight:bold}.member{font-size:9px}.dim{font-size:11px;fill:#34566b}.thin{stroke:#667f8e;stroke-width:1;fill:none}.memberline{stroke:#174f70;stroke-width:3;fill:none;stroke-linecap:round}.border{stroke:#314b5c;stroke-width:1;fill:none}</style>',
        f'<text x="55" y="42" class="title">{_safe_text(project_name)} · SUB-ASSEMBLY ARRANGEMENT</text>',
        f'<text x="55" y="68" class="subtitle">Assembly: {_safe_text(assembly_id)} | Revision: {_safe_text(revision)} | Units: m | Status: PRELIMINARY · REVIEW REQUIRED</text>',
    ]
    for view in views:
        name, (axis_a, axis_b), (x0, y0, box_w, box_h) = view["name"], view["axes"], view["box"]
        points = [(p[axis_a], p[axis_b]) for p in xyz]
        min_a, max_a = min(p[0] for p in points), max(p[0] for p in points)
        min_b, max_b = min(p[1] for p in points), max(p[1] for p in points)
        span_a, span_b = max(max_a - min_a, 1e-6), max(max_b - min_b, 1e-6)
        pad_x, pad_y = 45.0, 38.0
        scale = min((box_w - 2 * pad_x) / span_a, (box_h - 2 * pad_y) / span_b)
        used_w, used_h = span_a * scale, span_b * scale
        left = x0 + (box_w - used_w) / 2
        bottom = y0 + box_h - (box_h - used_h) / 2
        def project(jid):
            a, b = coords[jid][axis_a], coords[jid][axis_b]
            return left + (a - min_a) * scale, bottom - (b - min_b) * scale
        pieces.append(f'<text x="{x0}" y="{y0 - 15}" class="viewtitle">{_safe_text(name)}</text>')
        pieces.append(f'<rect x="{x0}" y="{y0}" width="{box_w}" height="{box_h}" class="border"/>')
        for member in selected:
            mid = str(member.get("member_id", ""))
            p1, p2 = project(str(member["start_joint"])), project(str(member["end_joint"]))
            pieces.append(f'<line x1="{p1[0]:.2f}" y1="{p1[1]:.2f}" x2="{p2[0]:.2f}" y2="{p2[1]:.2f}" class="memberline"/>')
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            pieces.append(f'<text x="{mx + 4:.2f}" y="{my - 4:.2f}" class="member">{_safe_text(mid)}</text>')
        for jid in used_joint_ids:
            px, py = project(jid)
            pieces.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3" fill="#d97728"/>')
        # Coordinate-based dimension chain for each distinct projected grid station.
        dim_y = y0 + box_h - 34
        chain_values = sorted({round(p[axis_a], 9) for p in points})
        chain_positions = [left + (value - min_a) * scale for value in chain_values]
        if len(chain_positions) >= 2:
            pieces.append(f'<line x1="{chain_positions[0]:.2f}" y1="{dim_y}" x2="{chain_positions[-1]:.2f}" y2="{dim_y}" class="thin"/>')
            for pos, value in zip(chain_positions, chain_values):
                pieces.append(f'<line x1="{pos:.2f}" y1="{dim_y-5}" x2="{pos:.2f}" y2="{dim_y+5}" class="thin"/>')
                pieces.append(f'<text x="{pos:.2f}" y="{dim_y-8}" text-anchor="middle" class="dim">{value:.3f}</text>')
            for idx in range(len(chain_positions)-1):
                mid_pos = (chain_positions[idx] + chain_positions[idx+1]) / 2
                segment = chain_values[idx+1] - chain_values[idx]
                pieces.append(f'<text x="{mid_pos:.2f}" y="{dim_y+14}" text-anchor="middle" class="dim">{segment:.3f}</text>')
        # Horizontal dimensions follow axis_a; omit a zero-span dimension rather than
        # presenting a misleading 0.000 m overall. Vertical dimensions follow axis_b.
        overall_y = y0 + box_h - 7
        if max_a - min_a > 1e-9:
            pieces.append(f'<line x1="{left:.2f}" y1="{overall_y}" x2="{left + used_w:.2f}" y2="{overall_y}" class="thin"/>')
            pieces.append(f'<text x="{left + used_w/2:.2f}" y="{overall_y-3}" text-anchor="middle" class="dim">OVERALL {span_a:.3f} m</text>')

        vertical_x = x0 + box_w - 38
        vertical_values = sorted({round(p[1], 9) for p in points})
        vertical_positions = [bottom - (value - min_b) * scale for value in vertical_values]
        if len(vertical_positions) >= 2:
            pieces.append(f'<line x1="{vertical_x:.2f}" y1="{vertical_positions[0]:.2f}" x2="{vertical_x:.2f}" y2="{vertical_positions[-1]:.2f}" class="thin"/>')
            for pos, value in zip(vertical_positions, vertical_values):
                pieces.append(f'<line x1="{vertical_x-5:.2f}" y1="{pos:.2f}" x2="{vertical_x+5:.2f}" y2="{pos:.2f}" class="thin"/>')
                pieces.append(f'<text x="{vertical_x-8:.2f}" y="{pos+4:.2f}" text-anchor="end" class="dim">{value:.3f}</text>')
            for idx in range(len(vertical_positions)-1):
                mid_pos = (vertical_positions[idx] + vertical_positions[idx+1]) / 2
                segment = vertical_values[idx+1] - vertical_values[idx]
                pieces.append(f'<text x="{vertical_x-12:.2f}" y="{mid_pos:.2f}" text-anchor="end" class="dim">{segment:.3f}</text>')
            pieces.append(f'<text x="{x0 + box_w - 8:.2f}" y="{(vertical_positions[0] + vertical_positions[-1]) / 2:.2f}" text-anchor="middle" class="dim" transform="rotate(-90 {x0 + box_w - 8:.2f} {(vertical_positions[0] + vertical_positions[-1]) / 2:.2f})">OVERALL {span_b:.3f} m</text>')
    pieces.extend([
        '<rect x="625" y="475" width="520" height="270" class="border"/>',
        '<text x="645" y="505" class="viewtitle">MODEL QUANTITY / DRAWING NOTES</text>',
        f'<text x="645" y="535" class="subtitle">Member count: {len(selected)}</text>',
        f'<text x="645" y="558" class="subtitle">Unique joints: {len(used_joint_ids)}</text>',
        f'<text x="645" y="581" class="subtitle">Overall X: {extents[0]:.3f} m | Y: {extents[1]:.3f} m | Z: {extents[2]:.3f} m</text>',
        '<text x="645" y="620" class="subtitle">Centreline arrangement only. Section outlines, cut lengths,</text>',
        '<text x="645" y="640" class="subtitle">connections, welds, bevels, root gaps and fabrication tolerances</text>',
        '<text x="645" y="660" class="subtitle">are not represented or verified on this sheet.</text>',
        '<text x="645" y="695" class="subtitle">NOT FOR FABRICATION · REVIEW REQUIRED</text>',
        '<rect x="55" y="770" width="1090" height="205" class="border"/>',
        '<text x="75" y="798" class="viewtitle">MEMBER / MATERIAL SCHEDULE · MODEL-DERIVED</text>',
    ])
    headers = [("MARK", 75), ("TYPE", 220), ("PROFILE / SECTION", 390), ("MATERIAL", 700), ("CL LENGTH (m)", 980)]
    for label, x in headers:
        pieces.append(f'<text x="{x}" y="824" class="subtitle">{label}</text>')
    for idx, member in enumerate(selected[:7]):
        y = 849 + idx * 17
        mid = str(member.get("member_id", ""))
        shape = str(member.get("section_shape", "UNSPECIFIED"))
        profile = str(member.get("profile_id", "UNASSIGNED"))
        material = str(member.get("material_grade", member.get("material", "UNSPECIFIED")))
        if shape == "PIPE":
            dims = f'OD {member.get("outer_diameter_m", "?")} / t {member.get("wall_thickness_m", "?")}'
        elif shape in ("BOX", "RHS", "SHS"):
            dims = f'{member.get("section_width_m", "?")} × {member.get("section_depth_m", "?")} / t {member.get("wall_thickness_m", "?")}'
        else:
            dims = shape
        length = math.dist(coords[str(member["start_joint"])], coords[str(member["end_joint"])])
        for value, x in [(mid, 75), (str(member.get("member_type", "UNSPECIFIED")), 220),
                         (f"{profile} · {dims}", 390), (material, 700), (f"{length:.3f}", 980)]:
            pieces.append(f'<text x="{x}" y="{y}" class="subtitle">{_safe_text(value)}</text>')
    if len(selected) > 7:
        pieces.append(f'<text x="75" y="972" class="subtitle">Remaining {len(selected)-7} members are listed in the XLSX schedule.</text>')
    pieces.extend([
        '<text x="75" y="995" class="subtitle">Centreline schedule only · NOT FOR FABRICATION · REVIEW REQUIRED</text>',
        '<rect x="55" y="1005" width="1090" height="30" class="border"/>',
        f'<text x="70" y="1025" class="subtitle">DRAWING: {_safe_text(drawing_number)}</text>',
        f'<text x="430" y="1025" class="subtitle">ASSEMBLY: {_safe_text(assembly_id)}</text>',
        f'<text x="830" y="1025" class="subtitle">REV: {_safe_text(revision)}</text>',
        '</svg>',
    ])
    return "\n".join(pieces)
