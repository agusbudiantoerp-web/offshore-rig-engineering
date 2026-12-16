"""Stage 6 validation and preliminary member screening.

Only the explicitly identified AISC 360-16-style Chapter E/H screening equations
below are calculated. This module is NOT a complete AISC implementation and does
not implement API RP 2A resistance equations. API RP 2A remains basis-capture only.
All outputs remain REVIEW REQUIRED pending clause/edition confirmation and review.
"""
from __future__ import annotations

import math
import numpy as np

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case


def _finite_positive(value, name):
    x = float(value)
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{name} must be finite and positive.")
    return x


def cantilever_uniform_load_benchmark(length_m=4.0, q_n_per_m=1000.0,
                                       stations=41, tolerance=0.02):
    """One-element Euler-Bernoulli cantilever vs exact uniform-load tip response."""
    L = _finite_positive(length_m, "length_m")
    q = _finite_positive(q_n_per_m, "q_n_per_m")
    E = 200e9
    profile = {"profile_id":"BENCH_CHS", "section_shape":"PIPE",
               "outer_diameter_m":0.4, "wall_thickness_m":0.02,
               "elastic_modulus_mpa":E/1e6, "density_kg_m3":7850.0}
    model = {"schema_version":"benchmark-1", "joints":[
        {"joint_id":"FIXED","x_m":0.0,"y_m":0.0,"z_m":0.0},
        {"joint_id":"TIP","x_m":L,"y_m":0.0,"z_m":0.0}],
        "members":[{"member_id":"CANT","start_joint":"FIXED","end_joint":"TIP",
                    "profile_id":"BENCH_CHS","local_y_reference":"GLOBAL_Z",
                    "material_properties":{"elastic_modulus_mpa":E/1e6,"density_kg_m3":7850.0}}],
        "profile_catalog":[profile]}
    assembly = assemble_global_stiffness(model)
    load = build_load_case(model, assembly, {"case_id":"BENCH_Q","type":"LIVE",
        "member_load_global_N_per_m":[0.0,0.0,-q]})
    result = solve_load_case(assembly, load, {"FIXED":[True]*6})
    props = assembly["element_data"][0]["section_properties"]
    # GLOBAL_Z reference maps to local-y for an X-axis member.
    I = props["Iz_m4"]
    exact_w = q*L**4/(8*E*I)
    exact_theta = q*L**3/(6*E*I)
    disp = result["joint_displacements"]["TIP"]
    numerical_w = abs(float(disp[2]))
    numerical_theta = abs(float(disp[5]))
    ew = abs(numerical_w-exact_w)/exact_w
    et = abs(numerical_theta-exact_theta)/exact_theta
    passed = max(ew,et) <= float(tolerance)
    return {"benchmark":"CANTILEVER_UNIFORM_DISTRIBUTED_LOAD",
        "analytical":{"tip_deflection_m":exact_w,"tip_rotation_rad":exact_theta},
        "numerical":{"tip_deflection_m":numerical_w,"tip_rotation_rad":numerical_theta},
        "relative_error":{"tip_deflection":ew,"tip_rotation":et},
        "tolerance":float(tolerance),"passed":passed,
        "engineering_status":"REVIEW REQUIRED",
        "note":"Single Euler-Bernoulli element; benchmark covers linear elastic prismatic cantilever only."}


def audit_global_equilibrium(model: dict, assembly: dict, load_case: dict,
                             response: dict, tolerance=1e-6):
    """Global force/moment residual from support reactions and equivalent applied loads."""
    joints = {str(j["joint_id"]): np.array([j["x_m"],j["y_m"],j["z_m"]],float)
              for j in model["joints"]}
    force = np.zeros(3); moment = np.zeros(3)
    def add_nodal(jid, values):
        nonlocal force, moment
        v = np.asarray(values,dtype=float)
        if v.shape != (6,) or not np.all(np.isfinite(v)):
            raise ValueError("Every nodal action must have six finite components.")
        force += v[:3]
        moment += v[3:] + np.cross(joints[jid],v[:3])
    for jid, values in load_case.get("nodal_loads",{}).items():
        add_nodal(jid,values)
    by_id = {e["member_id"]:e for e in assembly["element_data"]}
    for mid, values in load_case.get("element_loads_local",{}).items():
        e=by_id[mid]; fl=np.asarray(values,dtype=float)
        if fl.shape != (12,) or not np.all(np.isfinite(fl)):
            raise ValueError(f"{mid}: invalid 12-component element load.")
        R=e["rotation_local_from_global"]; T=np.zeros((12,12))
        for off in (0,3,6,9): T[off:off+3,off:off+3]=R
        fg=T.T@fl
        for end,jid in enumerate((next(m["start_joint"] for m in model["members"] if m["member_id"]==mid),
                                  next(m["end_joint"] for m in model["members"] if m["member_id"]==mid))):
            add_nodal(jid,fg[end*6:(end+1)*6])
    for jid, values in response.get("support_reactions",{}).items():
        add_nodal(jid,values)
    scale_f=max(1.0,sum(np.linalg.norm(np.asarray(v,dtype=float)[:3]) for v in load_case.get("nodal_loads",{}).values())
                +sum(np.linalg.norm(np.asarray(v,dtype=float)) for v in load_case.get("element_loads_local",{}).values()))
    scale_m=max(1.0,scale_f*max((np.linalg.norm(p) for p in joints.values()),default=1.0))
    rf=float(np.linalg.norm(force)/scale_f); rm=float(np.linalg.norm(moment)/scale_m)
    tol=float(tolerance)
    return {"force_residual_N":force.tolist(),"moment_residual_Nm":moment.tolist(),
        "normalized_force_residual":rf,"normalized_moment_residual":rm,
        "tolerance":tol,"passed":rf<=tol and rm<=tol,
        "engineering_status":"REVIEW REQUIRED",
        "note":"Global equilibrium uses equivalent nodal actions of consistent element loads."}


def convergence_audit(refinement_results: list[dict], quantity_keys=None, tolerance=0.02):
    """Compare successive mesh/station results; inputs must be independently solved refinements."""
    if len(refinement_results)<2:
        raise ValueError("At least two independently solved refinement levels are required.")
    keys=quantity_keys or ["max_displacement_m","max_stress_pa"]
    rows=[]
    for previous,current in zip(refinement_results[:-1],refinement_results[1:]):
        metrics={}
        for key in keys:
            if key not in previous or key not in current:
                continue
            a=float(previous[key]); b=float(current[key])
            if not math.isfinite(a) or not math.isfinite(b):
                raise ValueError(f"{key} values must be finite.")
            metrics[key]=abs(b-a)/max(abs(b),1e-15)
        rows.append({"from_level":previous.get("level"),"to_level":current.get("level"),
                     "relative_changes":metrics,
                     "passed":bool(metrics) and all(v<=float(tolerance) for v in metrics.values())})
    return {"comparisons":rows,"tolerance":float(tolerance),
        "converged":bool(rows) and all(x["passed"] for x in rows),
        "engineering_status":"REVIEW REQUIRED",
        "note":"Convergence is only as valid as the supplied independently re-solved refinement sequence."}


def _profile_dimensions(profile, props):
    shape=str(profile.get("section_shape","")).upper()
    if shape=="PIPE":
        d=float(profile["outer_diameter_m"]); t=float(profile["wall_thickness_m"])
        return d/2.0, d/2.0, d/2.0-t
    b=float(profile["section_width_m"]); h=float(profile["section_depth_m"]); t=float(profile["wall_thickness_m"])
    return b/2.0,h/2.0,min(b-2*t,h-2*t)/2.0


def aisc360_screening_check(member, profile, actions, effective_length_factor=1.0,
                             design_basis="AISC 360", edition="2016"):
    """Preliminary AISC-style compression/flexure interaction screen (not full code check)."""
    if design_basis != "AISC 360":
        raise ValueError("This numerical screening function is limited to AISC 360 basis.")
    props = __import__("engineering_validation.geometry.fem_frame",fromlist=["section_properties"]).section_properties(profile)
    mat=member.get("material_properties") or profile
    E=_finite_positive(float(mat.get("elastic_modulus_mpa",profile.get("elastic_modulus_mpa",200000.0)))*1e6,"E")
    Fy=_finite_positive(float(mat.get("fy_mpa",profile.get("fy_mpa",355.0)))*1e6,"Fy")
    A=props["area_m2"]; Iy=props["Iy_m4"]; Iz=props["Iz_m4"]
    rx=math.sqrt(Iy/A); ry=math.sqrt(Iz/A)
    L=_finite_positive(member.get("length_m",member.get("length",1.0)),"member length")
    K=_finite_positive(effective_length_factor,"effective_length_factor")
    slender=K*L/min(rx,ry)
    Fe=math.pi**2*E/slender**2
    ratio=math.sqrt(Fy/Fe)
    Fcr=(0.658**(ratio**2))*Fy if ratio<=1.5 else 0.877*Fe
    phi_c=0.9
    Pn=Fcr*A
    Pc=phi_c*Pn
    # Elastic section modulus; conservative rectangular/pipe gross extreme fibre.
    cy,cz,_=_profile_dimensions(profile,props)
    Sy=Iy/cz; Sz=Iz/cy
    # Input actions are absolute peak axial compression and moments, N/Nm.
    Pr=abs(float(actions.get("Pr_N",0.0)))
    Mry=abs(float(actions.get("Mry_Nm",0.0)))
    Mrz=abs(float(actions.get("Mrz_Nm",0.0)))
    if not all(math.isfinite(x) for x in (Pr,Mry,Mrz)):
        raise ValueError("Member actions must be finite.")
    # Elastic yield moment only; lateral-torsional/local buckling and section compactness omitted.
    phi_b=0.9
    Mcy=phi_b*Fy*Sy; Mcz=phi_b*Fy*Sz
    axial=Pr/Pc
    flex=Mry/Mcy+Mrz/Mcz
    unity=axial+8.0/9.0*flex if axial>=0.2 else axial/2.0+flex
    return {"member_id":str(member.get("member_id","")),
        "standard":"AISC 360","edition_basis":str(edition),
        "method":"PRELIMINARY_AISC_STYLE_E3_COMPRESSION_AND_H1_INTERACTION",
        "slenderness_KL_over_r":slender,"Fe_MPa":Fe/1e6,"Fcr_MPa":Fcr/1e6,
        "nominal_compression_capacity_N":Pn,"design_compression_capacity_N":Pc,
        "design_flexural_capacity_My_Nm":Mcy,"design_flexural_capacity_Mz_Nm":Mcz,
        "axial_ratio":axial,"flexural_ratio_sum":flex,"unity_ratio":unity,
        "screening_pass":unity<=1.0,
        "omissions":["AISC section classification/compactness","local buckling of HSS",
          "lateral-torsional buckling","torsional/flexural-torsional buckling",
          "second-order effects and B1/B2","residual stresses and imperfections",
          "shear/torsion interaction","connection design","load/resistance factor validation"],
        "engineering_status":"REVIEW REQUIRED",
        "warning":"Screening only; not a complete AISC 360 check or design certification."}


def dispatch_member_capacity(standard_code, member, profile, actions, **kwargs):
    """Fail closed for standards without clause-verified numerical implementation."""
    if standard_code == "AISC 360":
        return aisc360_screening_check(member,profile,actions,**kwargs)
    if standard_code in ("API RP 2A-LRFD","API RP 2A-WSD"):
        return {"standard":standard_code,"numerical_check_enabled":False,
            "status":"BLOCKED_NOT_IMPLEMENTED",
            "reason":"API RP 2A numerical member resistance provisions are not implemented and clause-verified.",
            "engineering_status":"REVIEW REQUIRED"}
    raise ValueError(f"No numerical member capacity implementation for {standard_code!r}.")
