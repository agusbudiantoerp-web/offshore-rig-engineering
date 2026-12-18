"""Preliminary member and connection review drawing generators.

Connection sheets are topology/assignment schematics, not verified surface-intersection
or fabrication geometry. No cut/preparation quantities are derived here.
"""
from __future__ import annotations
import math
from html import escape

STATUS = "PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC"

def _f(value, label):
    try: result = float(value)
    except (TypeError, ValueError, OverflowError) as exc: raise ValueError(f"{label} must be finite.") from exc
    if not math.isfinite(result): raise ValueError(f"{label} must be finite.")
    return result

def _s(value): return escape(str(value), quote=True)

def _model(joints, members):
    jm, mm = {}, {}
    for row in joints:
        key = str(row.get("joint_id", "")).strip()
        if not key or key in jm: raise ValueError("Joint IDs must be non-empty and unique.")
        jm[key] = tuple(_f(row[k], f"Joint {key} {k}") for k in ("x_m", "y_m", "z_m"))
    for row in members:
        key = str(row.get("member_id", "")).strip()
        if not key or key in mm: raise ValueError("Member IDs must be non-empty and unique.")
        a, b = str(row.get("start_joint", "")), str(row.get("end_joint", ""))
        if a not in jm or b not in jm: raise ValueError(f"Member {key} references an unknown endpoint.")
        if math.dist(jm[a], jm[b]) <= 1e-12: raise ValueError(f"Member {key} has zero geometric length.")
        mm[key] = row
    return jm, mm

def _section(member, profiles):
    catalog = {str(p.get("profile_id", "")): p for p in profiles}
    p = dict(catalog.get(str(member.get("profile_id", "")), {}))
    p.update({k: v for k, v in member.items() if v is not None})
    shape, t = str(p.get("section_shape", "")).upper(), _f(p.get("wall_thickness_m"), "Wall thickness")
    if shape == "PIPE":
        d = _f(p.get("outer_diameter_m"), "PIPE OD")
        if not 0 < t < d / 2: raise ValueError("PIPE section requires OD > 2t > 0.")
        dims, label = f"OD {d:.4f} m · t {t:.4f} m", f"Ø{d:.4f} m"
    elif shape in ("BOX", "RHS", "SHS"):
        b, h = _f(p.get("section_width_m"), "Section width"), _f(p.get("section_depth_m"), "Section depth")
        if not 0 < t < min(b, h) / 2: raise ValueError("BOX/RHS/SHS requires 2t < min(B,H).")
        dims, label = f"B {b:.4f} m · H {h:.4f} m · t {t:.4f} m", f"{b:.4f} × {h:.4f} m"
    else: raise ValueError(f"Unsupported or unspecified section shape: {shape or 'UNSPECIFIED'}.")
    return shape, dims, label, p

def generate_member_detail_svg(joints, members, member_id, profiles=(), *, drawing_number="MEM-DET-001", revision="A"):
    """Model-derived member sheet; length is centreline length, never cut length."""
    jm, mm = _model(joints, members)
    mid = str(member_id)
    if mid not in mm: raise ValueError(f"Unknown member ID {mid}.")
    m = mm[mid]
    shape, dims, section, p = _section(m, profiles)
    a, b = str(m["start_joint"]), str(m["end_joint"])
    p0, p1, length = jm[a], jm[b], math.dist(jm[a], jm[b])
    grade = m.get("material_grade", p.get("material_grade", "UNSPECIFIED"))
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="680" viewBox="0 0 1100 680">',
        '<rect width="1100" height="680" fill="#fff"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#172b3a}.h{font-size:22px;font-weight:bold}.s{font-size:14px}.d{font-size:13px;fill:#34566b}.ln{stroke:#174f70;stroke-width:8;stroke-linecap:round}.thin{stroke:#667f8e;stroke-width:1.5;fill:none}.box{stroke:#314b5c;fill:none}</style>',
        f'<text x="45" y="42" class="h">MEMBER DETAIL · {_s(mid)}</text>',
        f'<text x="45" y="70" class="s">Drawing {_s(drawing_number)} · Rev {_s(revision)} · PRELIMINARY / REVIEW REQUIRED</text>',
        '<rect x="45" y="100" width="1010" height="285" class="box"/>',
        '<text x="65" y="130" class="s">LONGITUDINAL ELEVATION · CENTRELINE ONLY</text>',
        '<line x1="150" y1="245" x2="950" y2="245" class="ln"/>',
        '<line x1="150" y1="305" x2="950" y2="305" class="thin"/>',
        '<line x1="150" y1="295" x2="150" y2="315" class="thin"/>',
        '<line x1="950" y1="295" x2="950" y2="315" class="thin"/>',
        f'<text x="550" y="292" text-anchor="middle" class="d">CENTRELINE LENGTH {length:.4f} m — NOT CUT LENGTH</text>',
        f'<text x="150" y="215" class="d">START {_s(a)}</text>',
        f'<text x="950" y="215" text-anchor="end" class="d">END {_s(b)}</text>',
        '<rect x="45" y="410" width="490" height="190" class="box"/>',
        '<text x="65" y="440" class="s">SECTION INPUT · NOT TO SCALE</text>',
        f'<text x="65" y="480" class="d">{_s(shape)} · {_s(section)}</text>',
        f'<text x="65" y="510" class="d">{_s(dims)}</text>',
        '<rect x="565" y="410" width="490" height="190" class="box"/>',
        '<text x="585" y="440" class="s">MODEL / ASSIGNMENT DATA</text>',
        f'<text x="585" y="475" class="d">Material: {_s(grade)}</text>',
        f'<text x="585" y="500" class="d">Local Y: {_s(m.get("local_y_reference", "UNASSIGNED"))} · Roll: {_s(m.get("section_roll_deg", "UNASSIGNED"))}°</text>',
        f'<text x="585" y="525" class="d">Start connection: {_s(m.get("start_connection_type", "UNASSIGNED"))} · End: {_s(m.get("end_connection_type", "UNASSIGNED"))}</text>',
        f'<text x="585" y="550" class="d">Start XYZ: {p0[0]:.4f}, {p0[1]:.4f}, {p0[2]:.4f} m</text>',
        f'<text x="585" y="575" class="d">End XYZ: {p1[0]:.4f}, {p1[1]:.4f}, {p1[2]:.4f} m</text>',
        '<text x="45" y="630" class="s">NO CUT LENGTH · NO BEVEL / COPE · NO WELD QUANTITY</text>',
        f'<text x="45" y="655" class="s">{_s(STATUS)}</text>', '</svg>',
    ])

def build_connection_detail_readiness(joints, members, profiles=()):
    """Gate fabrication details; the current model supplies topology, not surface geometry."""
    jm, mm = _model(joints, members)
    catalog = {str(p.get("profile_id", "")): p for p in profiles}
    incidence = {jid: [] for jid in jm}
    for mid, m in mm.items():
        for end in ("start", "end"): incidence[str(m[f"{end}_joint"])].append((mid, end, m))
    connections = []
    for jid, connected in incidence.items():
        if len(connected) < 2: continue
        entries = []
        for mid, end, m in connected:
            p = catalog.get(str(m.get("profile_id", "")), {})
            entries.append({"member_id": mid, "end": end.upper(),
                "section_shape": str(m.get("section_shape") or p.get("section_shape") or "UNSPECIFIED").upper(),
                "profile_id": str(m.get("profile_id", "")),
                "connection_id": str(m.get(f"{end}_connection_id", "")),
                "connection_type": str(m.get(f"{end}_connection_type", "UNASSIGNED")).upper()})
        connections.append({"joint_id": jid, "coordinates_m": jm[jid], "incident_members": entries,
            "surface_intersection_verified": False, "fabrication_detail_eligible": False,
            "blockers": ["Physical member surface intersection / penetration geometry is not modelled.",
                "Validated cope, saddle, bevel, root-gap and end-preparation geometry is absent.",
                "Approved connection detailing rule and independent review record are absent."]})
    return {"status": "REVIEW REQUIRED", "scope": "SHARED-NODE TOPOLOGY AND ASSIGNED INPUTS ONLY",
        "surface_intersection_verified": False, "fabrication_detail_eligible": False,
        "connection_count": len(connections), "connections": connections}

def generate_connection_review_svg(joints, members, joint_id, profiles=(), *, drawing_number="CONN-REV-001", revision="A"):
    """Topology-only connection review sheet, explicitly not a fabrication detail."""
    readiness = build_connection_detail_readiness(joints, members, profiles)
    row = next((r for r in readiness["connections"] if r["joint_id"] == str(joint_id)), None)
    if row is None: raise ValueError(f"Joint {joint_id} is not a multi-member connection.")
    x, y, z = row["coordinates_m"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="680" viewBox="0 0 1000 680">',
        '<rect width="1000" height="680" fill="#fff"/>',
        '<style>text{font-family:Arial,sans-serif;fill:#172b3a}.h{font-size:22px;font-weight:bold}.s{font-size:14px}.d{font-size:13px;fill:#34566b}.box{stroke:#314b5c;fill:none}</style>',
        f'<text x="45" y="42" class="h">CONNECTION REVIEW SCHEMATIC · {_s(joint_id)}</text>',
        f'<text x="45" y="70" class="s">Drawing {_s(drawing_number)} · Rev {_s(revision)} · NOT A FABRICATION DETAIL</text>',
        f'<text x="45" y="110" class="d">Joint XYZ: {x:.4f}, {y:.4f}, {z:.4f} m</text>',
        '<rect x="45" y="140" width="910" height="340" class="box"/>',
        '<text x="65" y="172" class="s">INCIDENT MEMBER / CONNECTION ASSIGNMENTS</text>']
    for i, e in enumerate(row["incident_members"]):
        yy = 210 + i * 38
        parts.append(f'<text x="70" y="{yy}" class="d">{_s(e["member_id"])} · {_s(e["end"])} · {_s(e["section_shape"])} · {_s(e["profile_id"] or "NO PROFILE")} · {_s(e["connection_type"])} · {_s(e["connection_id"] or "NO ID")}</text>')
    parts.extend(['<rect x="45" y="500" width="910" height="120" class="box"/>',
        '<text x="65" y="530" class="s">GEOMETRY GATE: BLOCKED</text>',
        '<text x="65" y="555" class="d">Physical surface intersection and end-preparation geometry are not verified.</text>',
        '<text x="65" y="580" class="d">No cope / saddle / bevel / root gap / weld size or quantity is inferred.</text>',
        f'<text x="45" y="650" class="s">{_s(STATUS)}</text>', '</svg>'])
    return "\n".join(parts)
