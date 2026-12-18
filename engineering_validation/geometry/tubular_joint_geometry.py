"""Analytical tubular-to-tubular cylinder surface intersection geometry.

This module computes finite-cylinder surface intersection curves from member
centre-lines and PIPE OD/wall inputs. It is a geometric kernel, not a weld,
cutting, bevel, cope, or fabrication release calculator.
"""
from __future__ import annotations
import math


def _vec(value, label):
    try: out = tuple(float(x) for x in value)
    except (TypeError, ValueError, OverflowError) as exc: raise ValueError(f"{label} must be a finite 3-vector.") from exc
    if len(out) != 3 or not all(math.isfinite(x) for x in out): raise ValueError(f"{label} must be a finite 3-vector.")
    return out

def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _add(a,b): return tuple(x+y for x,y in zip(a,b))
def _sub(a,b): return tuple(x-y for x,y in zip(a,b))
def _mul(a,s): return tuple(x*s for x in a)
def _norm(a): return math.sqrt(_dot(a,a))
def _unit(a,label):
    n=_norm(a)
    if n <= 1e-12: raise ValueError(f"{label} has zero length.")
    return _mul(a,1.0/n)
def _cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

def _section(member, profiles):
    profile_ids=[str(p.get("profile_id","")).strip() for p in profiles]
    if any(not pid for pid in profile_ids) or len(profile_ids)!=len(set(profile_ids)):
        raise ValueError("Profile IDs must be non-empty and unique.")
    catalog={str(p.get("profile_id","")):p for p in profiles}
    p=dict(catalog.get(str(member.get("profile_id","")),{}))
    p.update({k:v for k,v in member.items() if v is not None})
    if str(p.get("section_shape","")).upper() != "PIPE":
        raise ValueError(f"Member {member.get('member_id')} must have PIPE section.")
    try: od, wall=float(p["outer_diameter_m"]),float(p["wall_thickness_m"])
    except (KeyError,TypeError,ValueError,OverflowError) as exc: raise ValueError("PIPE OD and wall thickness are required.") from exc
    if not math.isfinite(od) or not math.isfinite(wall) or od <= 0 or wall <= 0 or 2*wall >= od:
        raise ValueError("PIPE requires finite OD > 2t > 0.")
    return od/2.0, od/2.0-wall

def _basis(axis, reference=None, roll_deg=0.0):
    u=_unit(axis,"Member axis")
    if isinstance(reference, str):
        name = reference.strip().upper()
        named_refs = {"GLOBAL_X": (1.0,0.0,0.0), "GLOBAL_Y": (0.0,1.0,0.0),
                      "GLOBAL_Z": (0.0,0.0,1.0)}
        if name and name not in named_refs:
            raise ValueError(f"Unsupported local-Y reference {reference!r}.")
        reference = named_refs.get(name, (0.0,0.0,1.0))
    if reference is None:
        reference = (0.0,0.0,1.0)
    ref=_vec(reference,"Local-Y reference")
    projected=_sub(ref,_mul(u,_dot(ref,u)))
    if _norm(projected) <= 1e-10:
        # Match member_section_display's established fallback convention.
        ref=(0.0,1.0,0.0) if abs(u[1]) < 0.9 else (1.0,0.0,0.0)
        projected=_sub(ref,_mul(u,_dot(ref,u)))
    v=_unit(projected,"Local-Y reference")
    w=_unit(_cross(u,v),"Local-Z basis")
    try: roll=math.radians(float(roll_deg))
    except (TypeError,ValueError,OverflowError) as exc: raise ValueError("Section roll must be finite.") from exc
    if not math.isfinite(roll): raise ValueError("Section roll must be finite.")
    vr=_add(_mul(v,math.cos(roll)),_mul(w,math.sin(roll)))
    wr=_add(_mul(w,math.cos(roll)),_mul(v,-math.sin(roll)))
    return u,vr,wr

def member_local_frame(joints, member, *, at_joint, profiles=()):
    """Return joint-outward axis and right-handed local frame for one member end."""
    jm={}
    for row in joints:
        key=str(row.get("joint_id","")).strip()
        if not key or key in jm: raise ValueError("Joint IDs must be non-empty and unique.")
        jm[key]=_vec((row.get("x_m"),row.get("y_m"),row.get("z_m")), "Joint coordinates")
    jid=str(at_joint)
    if jid not in jm: raise ValueError(f"Unknown joint {jid}.")
    start,end=str(member.get("start_joint","")),str(member.get("end_joint",""))
    if jid==start: other=end
    elif jid==end: other=start
    else: raise ValueError(f"Member {member.get('member_id')} is not incident to joint {jid}.")
    if other not in jm: raise ValueError("Member endpoint references an unknown joint.")
    origin=jm[jid]; delta=_sub(jm[other],origin); length=_norm(delta)
    if length<=1e-12: raise ValueError("Member has zero geometric length.")
    ref=member.get("local_y_reference")
    if isinstance(ref,dict): ref=(ref.get("x"),ref.get("y"),ref.get("z"))
    roll=member.get("section_roll_deg",0.0)
    u,v,w=_basis(delta,ref,roll)
    ro,ri=_section(member,profiles)
    return {"member_id":str(member.get("member_id","")), "joint_id":jid,
            "origin_m":origin,"axis":u,"local_y":v,"local_z":w,
            "length_m":length,"outer_radius_m":ro,"inner_radius_m":ri,
            "section_roll_deg":float(roll)}

def _cylinder_intersection(frame_a, radius_a, frame_b, radius_b, samples, tolerance,
                           *, extend_a=False, extend_b=False):
    u,v,w=frame_a["axis"],frame_a["local_y"],frame_a["local_z"]
    ub=frame_b["axis"]; origin=frame_a["origin_m"]; other_origin=frame_b["origin_m"]
    offset=_sub(origin,other_origin)
    c=_dot(u,ub); aa=1.0-c*c
    if aa <= 1e-10: raise ValueError("Near-parallel cylinder axes do not define a stable discrete intersection.")
    points=[]
    for i in range(samples):
        theta=2.0*math.pi*i/samples
        radial=_mul(_add(_mul(v,math.cos(theta)),_mul(w,math.sin(theta))),radius_a)
        q0=_add(offset,radial)
        bcoef=2.0*(_dot(u,q0)-c*_dot(ub,q0))
        ccoef=_dot(q0,q0)-_dot(ub,q0)**2-radius_b**2
        disc=bcoef*bcoef-4.0*aa*ccoef
        if disc < -tolerance: continue
        root=math.sqrt(max(0.0,disc))
        for s in sorted(((-bcoef-root)/(2.0*aa),(-bcoef+root)/(2.0*aa))):
            t=_dot(ub,_add(q0,_mul(u,s)))
            s_min = -frame_a["length_m"] if extend_a else 0.0
            t_min = -frame_b["length_m"] if extend_b else 0.0
            if s_min-tolerance <= s <= frame_a["length_m"]+tolerance and t_min-tolerance <= t <= frame_b["length_m"]+tolerance:
                xyz=_add(origin,_add(_mul(u,s),radial))
                # Residuals are the actual signed radial-distance errors on both cylinders.
                ra=_norm(_sub(_sub(xyz,origin),_mul(u,s)))
                qb=_sub(xyz,other_origin); rb=_norm(_sub(qb,_mul(ub,_dot(qb,ub))))
                points.append({"theta_rad":theta,"xyz_m":xyz,"station_a_m":s,"station_b_m":t,
                               "radius_a_residual_m":ra-radius_a,"radius_b_residual_m":rb-radius_b})
    points.sort(key=lambda p:(p["theta_rad"],p["station_a_m"]))
    return points

def build_tubular_joint_geometry(joints, members, profiles, joint_id, *, samples=720, tolerance_m=1e-8,
                                 build_solids=False, chord_member_id=None,
                                 circumferential_sections=96, joint_end_offsets_m=None):
    """Compute outer/inner finite-cylinder intersection curves for each member pair.

    All member axes are directed outward from the shared node. Results describe
    exact implicit-cylinder intersections sampled in angle; no boolean-trimmed
    solid or fabrication-ready cope is claimed.
    """
    if isinstance(samples,bool) or not isinstance(samples,int) or samples<72 or samples>10000:
        raise ValueError("samples must be an integer from 72 to 10000.")
    tol=float(tolerance_m)
    if not math.isfinite(tol) or tol<=0: raise ValueError("tolerance_m must be finite and positive.")
    jid=str(joint_id)
    incident=[m for m in members if jid in (str(m.get("start_joint","")),str(m.get("end_joint","")))]
    if len(incident)<2: raise ValueError("Joint must connect at least two members.")
    incident_ids=[str(m.get("member_id","")).strip() for m in incident]
    if any(not mid for mid in incident_ids) or len(incident_ids)!=len(set(incident_ids)):
        raise ValueError("Incident member IDs must be non-empty and unique.")
    frames=[member_local_frame(joints,m,at_joint=jid,profiles=profiles) for m in incident]
    offsets = joint_end_offsets_m or {}
    if not isinstance(offsets, dict):
        raise ValueError("joint_end_offsets_m must map incident member IDs to 3D offsets in metres.")
    incident_set = set(incident_ids)
    unknown_offsets = set(str(key) for key in offsets) - incident_set
    if unknown_offsets:
        raise ValueError("Joint-end offsets reference non-incident members: " + ", ".join(sorted(unknown_offsets)))
    jm = {str(row.get("joint_id","")): _vec((row.get("x_m"),row.get("y_m"),row.get("z_m")), "Joint coordinates") for row in joints}
    offset_map = {}
    for frame, member in zip(frames, incident):
        raw_offset = offsets.get(frame["member_id"], (0.0, 0.0, 0.0))
        offset = _vec(raw_offset, f"Joint-end offset for {frame['member_id']}")
        offset_map[frame["member_id"]] = offset
        if _norm(offset) > 0.0:
            origin = _add(jm[jid], offset)
            start_id, end_id = str(member.get("start_joint","")), str(member.get("end_joint",""))
            far_id = end_id if start_id == jid else start_id
            delta = _sub(jm[far_id], origin)
            length = _norm(delta)
            if length <= 1e-12:
                raise ValueError(f"Joint-end offset collapses member {frame['member_id']} to zero length.")
            ref = member.get("local_y_reference")
            if isinstance(ref, dict):
                ref = (ref.get("x"), ref.get("y"), ref.get("z"))
            axis, local_y, local_z = _basis(delta, ref, member.get("section_roll_deg", 0.0))
            frame.update({"origin_m": origin, "axis": axis, "local_y": local_y,
                          "local_z": local_z, "length_m": length,
                          "joint_end_offset_m": offset})
        else:
            frame["joint_end_offset_m"] = offset
    has_offsets = any(_norm(value) > 0.0 for value in offset_map.values())
    if chord_member_id is not None:
        chosen_chord = str(chord_member_id)
        if chosen_chord not in {f["member_id"] for f in frames}:
            raise ValueError("Selected chord member is not incident to the joint.")
    else:
        leg_candidates=[str(m.get("member_id","")) for m in incident
                        if "LEG" in str(m.get("member_type",m.get("kind",""))).upper()]
        if len(incident) >= 3:
            raise ValueError("Three-member and multi-member joints require users to select chord_member_id explicitly.")
        if len(leg_candidates)>1:
            raise ValueError("Multiple LEG members meet this joint; select chord_member_id explicitly.")
        chosen_chord=leg_candidates[0] if leg_candidates else max(frames,key=lambda f:f["outer_radius_m"])["member_id"]
    pairs=[]
    for i in range(len(frames)):
        for j in range(i+1,len(frames)):
            fa,fb=frames[i],frames[j]
            extend_a=fa["member_id"]==chosen_chord
            extend_b=fb["member_id"]==chosen_chord
            curves={}
            for sa,ra in (("OUTER",fa["outer_radius_m"]),("INNER",fa["inner_radius_m"])):
                for sb,rb in (("OUTER",fb["outer_radius_m"]),("INNER",fb["inner_radius_m"])):
                    key=f"{sa}_A__{sb}_B"
                    curves[key]=_cylinder_intersection(fa,ra,fb,rb,samples,tol,
                        extend_a=extend_a,extend_b=extend_b)
            oo=curves["OUTER_A__OUTER_B"]
            residual=max((max(abs(p["radius_a_residual_m"]),abs(p["radius_b_residual_m"])) for p in oo),default=None)
            pairs.append({"member_a":fa["member_id"],"member_b":fb["member_id"],
                "axis_angle_deg":math.degrees(math.acos(max(-1.0,min(1.0,abs(_dot(fa["axis"],fb["axis"])))))),
                "curves":curves,"outer_outer_point_count":len(oo),
                "max_outer_outer_residual_m":residual,
                "intersection_found":bool(oo)})
    result = {"joint_id":jid,"status":"PRELIMINARY — GEOMETRY REVIEW REQUIRED",
        "method":"FINITE RIGHT-CIRCULAR CYLINDER IMPLICIT INTERSECTION; ANGULAR SAMPLING",
        "joint_end_offsets_m": {key: value for key, value in offset_map.items()},
        "eccentric_or_offset_joint": has_offsets,
        "geometry_validation_status": ("OFFSET SADDLE SOLID REVIEW" if has_offsets
            else "COMMON-NODE SADDLE SOLID REVIEW"),
        "frames":frames,"member_pairs":pairs,"chord_member_id":chosen_chord,
        "surface_intersection_computed":True,"boolean_trimmed_solids_generated":False,
        "fabrication_cut_geometry_verified":False,
        "limitations":["Analytical intersection curves are angularly sampled.",
          "No cut-length, bevel, cope, saddle allowance, root gap or weld quantity is calculated.",
          "Independent CSG benchmark and mesh-convergence evidence are required before fabrication use."]}
    if build_solids:
        if isinstance(circumferential_sections, bool) or not isinstance(circumferential_sections, int) or circumferential_sections < 32:
            raise ValueError("circumferential_sections must be an integer >= 32.")
        solid_members = []
        jm = {str(j.get("joint_id","")): _vec((j.get("x_m"),j.get("y_m"),j.get("z_m")), "Joint coordinates") for j in joints}
        for member in incident:
            mid = str(member.get("member_id",""))
            a_id, b_id = str(member.get("start_joint","")), str(member.get("end_joint",""))
            far_id = b_id if a_id == jid else a_id
            far = jm[far_id]
            outer, inner = _section(member, profiles)
            kind_text = str(member.get("member_type", member.get("kind", ""))).upper()
            solid_members.append({"member_id":mid,"kind":"BRACE",
                "start_xyz_m":jm[jid],"end_xyz_m":far,
                "diameter_m":2.0*outer,"wall_thickness_m":outer-inner})
        for row in solid_members:
            if row["member_id"] == chosen_chord:
                row["kind"] = "LEG"
        from engineering_validation.benchmarks.tubular_joint_solid import build_watertight_tubular_joint
        solid = build_watertight_tubular_joint(
            jm[jid], solid_members, circumferential_sections=circumferential_sections,
            root_face_m=0.0, root_gap_m=0.0, apply_bevel_preparation=False,
            joint_end_offsets_m=offset_map)
        result["solid_geometry"] = solid
        result["chord_member_id"] = chosen_chord
        result["boolean_trimmed_solids_generated"] = True
        result["penetration_and_saddle_geometry_computed"] = bool(solid["independent_saddle_checks"])
        result["cut_boundary_basis"] = "OUTER/OUTER CYLINDER INTERSECTION CURVE; NOT A FABRICATION CUT-LENGTH"
        result["bevel_preparation_applied"] = False
        result["independent_saddle_checks"] = solid["independent_saddle_checks"]
        result["geometry_validation_status"] = solid["geometry_validation_status"]
        if has_offsets:
            result["geometry_validation_status"] = (
                "OFFSET SADDLE SOLID — INDEPENDENT REFERENCE REQUIRED"
                if solid["geometry_validation_status"].startswith("SADDLE_GEOMETRY_CHECKS_PASS")
                else "REVIEW REQUIRED"
            )
        result["limitations"].append("Boolean solids are nominal ideal-cylinder geometry; verify tolerances and convergence independently.")
    else:
        result["penetration_and_saddle_geometry_computed"] = False
        result["bevel_preparation_applied"] = False
    return result
