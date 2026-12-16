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
    numerical_theta = abs(float(disp[4]))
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
    # Normalize force and moment independently; never mix N and Nm in one scale.
    scale_f=0.0; scale_m=0.0
    for jid,values in load_case.get("nodal_loads",{}).items():
        v=np.asarray(values,dtype=float)
        if v.shape!=(6,) or not np.all(np.isfinite(v)):
            raise ValueError(f"{jid}: invalid six-component nodal load.")
        scale_f+=float(np.linalg.norm(v[:3]))
        scale_m+=float(np.linalg.norm(v[3:]+np.cross(joints[jid],v[:3])))
    for mid,values in load_case.get("element_loads_local",{}).items():
        e=by_id[mid]; fl=np.asarray(values,dtype=float); R=e["rotation_local_from_global"]
        T=np.zeros((12,12))
        for off in (0,3,6,9): T[off:off+3,off:off+3]=R
        fg=T.T@fl
        member=next(m for m in model["members"] if m["member_id"]==mid)
        for end,jid in enumerate((member["start_joint"],member["end_joint"])):
            v=fg[end*6:(end+1)*6]
            scale_f+=float(np.linalg.norm(v[:3]))
            scale_m+=float(np.linalg.norm(v[3:]+np.cross(joints[jid],v[:3])))
    scale_f=max(1.0,scale_f); scale_m=max(1.0,scale_m)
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


def _benchmark_profile():
    return {"profile_id":"BENCH_CHS","section_shape":"PIPE","outer_diameter_m":0.4,
            "wall_thickness_m":0.02,"elastic_modulus_mpa":200000.0,
            "fy_mpa":355.0,"density_kg_m3":7850.0}


def _benchmark_model(joints, members):
    profile=_benchmark_profile()
    enriched=[]
    for member in members:
        row=dict(member)
        row.setdefault("profile_id","BENCH_CHS")
        row.setdefault("local_y_reference","GLOBAL_Z")
        row.setdefault("material_properties",{"elastic_modulus_mpa":200000.0,"density_kg_m3":7850.0})
        enriched.append(row)
    return {"schema_version":"benchmark-1","joints":joints,"members":enriched,
            "profile_catalog":[profile]}


def portal_frame_independent_benchmark(tolerance=1e-6):
    """One-bay portal frame compared with a separately assembled 2D frame stiffness reference.

    Reference uses an independently coded 3x3/node planar frame formulation in the X-Z plane.
    """
    E=200e9; Lc=3.0; Lb=6.0; P=10000.0
    joints=[
        {"joint_id":"A","x_m":0.0,"y_m":0.0,"z_m":0.0},
        {"joint_id":"B","x_m":Lb,"y_m":0.0,"z_m":0.0},
        {"joint_id":"C","x_m":0.0,"y_m":0.0,"z_m":Lc},
        {"joint_id":"D","x_m":Lb,"y_m":0.0,"z_m":Lc}]
    members=[
        {"member_id":"AC","start_joint":"A","end_joint":"C","local_y_reference":"GLOBAL_X"},
        {"member_id":"BD","start_joint":"B","end_joint":"D","local_y_reference":"GLOBAL_X"},
        {"member_id":"CD","start_joint":"C","end_joint":"D","local_y_reference":"GLOBAL_Z"}]
    model=_benchmark_model(joints,members)
    assembly=assemble_global_stiffness(model)
    load={"case_id":"PORTAL_TOP_SHEAR","nodal_loads":{
        "A":[0,0,0,0,0,0],"B":[0,0,0,0,0,0],
        "C":[P/2,0,0,0,0,0],"D":[P/2,0,0,0,0,0]},
        "element_loads_local":{}}
    response=solve_load_case(assembly,load,{"A":[True]*6,"B":[True]*6})
    # Independent planar reference: DOFs [Ux, Uz, Ry] per node.
    index={j["joint_id"]:i for i,j in enumerate(joints)}
    Kr=np.zeros((12,12))
    profile=_benchmark_profile()
    from engineering_validation.geometry.fem_frame import section_properties, local_axes
    props=section_properties(profile); A=props["area_m2"]; Iz=props["Iz_m4"]
    for m in members:
        p0=np.array([next(j for j in joints if j["joint_id"]==m["start_joint"])[k] for k in ("x_m","z_m")],float)
        p1=np.array([next(j for j in joints if j["joint_id"]==m["end_joint"])[k] for k in ("x_m","z_m")],float)
        dx,dz=p1-p0; length=float(np.hypot(dx,dz)); cx=dx/length; sz=dz/length
        R3=local_axes([p0[0],0,p0[1]],[p1[0],0,p1[1]],m["local_y_reference"])
        # local transverse axis is in the X-Z plane; local z rotation is signed global Ry.
        eyx,eyz=R3[1,0],R3[1,2]
        rot_sign=R3[2,1]
        T=np.array([[cx,sz,0], [eyx,eyz,0], [0,0,rot_sign]],float)
        kl=np.zeros((6,6))
        kl[np.ix_([0,3],[0,3])]=E*A/length*np.array([[1,-1],[-1,1]],float)
        q=E*Iz/length**3
        kl[np.ix_([1,2,4,5],[1,2,4,5])]=q*np.array([
            [12,6*length,-12,6*length],
            [6*length,4*length**2,-6*length,2*length**2],
            [-12,-6*length,12,-6*length],
            [6*length,2*length**2,-6*length,4*length**2]],float)
        TT=np.zeros((6,6))
        TT[:3,:3]=T; TT[3:,3:]=T
        kg=TT.T@kl@TT
        dofs=[index[m["start_joint"]]*3+i for i in range(3)]+[index[m["end_joint"]]*3+i for i in range(3)]
        Kr[np.ix_(dofs,dofs)]+=kg
    Fr=np.zeros(12); Fr[index["C"]*3]=P/2; Fr[index["D"]*3]=P/2
    fixed=np.array([0,1,2,3,4,5],int); free=np.array([i for i in range(12) if i not in fixed],int)
    Ur=np.zeros(12); Ur[free]=np.linalg.solve(Kr[np.ix_(free,free)],Fr[free])
    errors={}
    for jid in ("C","D"):
        i=index[jid]
        numeric=np.asarray(response["joint_displacements"][jid],float)
        reference=Ur[i*3:(i+1)*3]
        for label,nv,rv in zip(("Ux_m","Uz_m","Ry_rad"),(numeric[0],numeric[2],numeric[4]),reference):
            errors[f"{jid}.{label}"]=abs(nv-rv)/max(abs(rv),1e-14)
    translation_scale=max(1e-14,max(float(np.linalg.norm(Ur[index[jid]*3:index[jid]*3+2])) for jid in ("C","D")))
    rotation_scale=max(1e-14,max(abs(float(Ur[index[jid]*3+2])) for jid in ("C","D")))
    max_error=max(
        abs(float(np.asarray(response["joint_displacements"][jid])[dof])-float(Ur[index[jid]*3+rdof])) /
        (translation_scale if dof in (0,2) else rotation_scale)
        for jid in ("C","D") for dof,rdof in ((0,0),(2,1),(4,2)))
    return {"benchmark":"ONE_BAY_ONE_STOREY_PORTAL_FRAME",
        "reference":"INDEPENDENT_PLANAR_2D_FRAME_STIFFNESS_ASSEMBLY",
        "max_relative_error":max_error,"relative_errors":errors,
        "tolerance":float(tolerance),"passed":max_error<=float(tolerance),
        "engineering_status":"REVIEW REQUIRED",
        "note":"Prismatic elastic members, rigid joints, fixed bases, first-order Euler-Bernoulli assumptions."}


def space_frame_3d_independent_benchmark(tolerance=1e-6):
    """Three orthogonal cantilever arms; each tip response compared to closed-form beam theory."""
    E=200e9; L=2.5; P=5000.0
    joints=[{"joint_id":"O","x_m":0.0,"y_m":0.0,"z_m":0.0},
        {"joint_id":"X","x_m":L,"y_m":0.0,"z_m":0.0},
        {"joint_id":"Y","x_m":0.0,"y_m":L,"z_m":0.0},
        {"joint_id":"Z","x_m":0.0,"y_m":0.0,"z_m":L}]
    members=[
        {"member_id":"OX","start_joint":"O","end_joint":"X","local_y_reference":"GLOBAL_Z"},
        {"member_id":"OY","start_joint":"O","end_joint":"Y","local_y_reference":"GLOBAL_Z"},
        {"member_id":"OZ","start_joint":"O","end_joint":"Z","local_y_reference":"GLOBAL_X"}]
    model=_benchmark_model(joints,members)
    assembly=assemble_global_stiffness(model)
    profile=_benchmark_profile()
    props=assembly["element_data"][0]["section_properties"]
    Iz=props["Iz_m4"]
    loads={jid:[0.0]*6 for jid in ("O","X","Y","Z")}
    expected={}
    for member,tip in zip(members,("X","Y","Z")):
        element=next(e for e in assembly["element_data"] if e["member_id"]==member["member_id"])
        R=element["rotation_local_from_global"]
        # Independent closed-form local-y cantilever tip displacement and rotation.
        local_force=np.array([0.0,P,0.0])
        loads[tip][:3]=(R.T@local_force).tolist()
        local_u=P*L**3/(3*E*Iz)
        local_r=P*L**2/(2*E*Iz)
        expected[tip]={"translation":R.T@np.array([0.0,local_u,0.0]),
                       "rotation":R.T@np.array([0.0,0.0,local_r])}
    load={"case_id":"SPACE_FRAME_3D_TIP_LOADS","nodal_loads":loads,"element_loads_local":{}}
    response=solve_load_case(assembly,load,{"O":[True]*6})
    errors={}
    for tip in ("X","Y","Z"):
        numeric=np.asarray(response["joint_displacements"][tip],float)
        ref=expected[tip]
        for axis in range(3):
            errors[f"{tip}.translation_{axis}"]=abs(numeric[axis]-ref["translation"][axis])/max(abs(ref["translation"][axis]),1e-14)
            errors[f"{tip}.rotation_{axis}"]=abs(numeric[axis+3]-ref["rotation"][axis])/max(abs(ref["rotation"][axis]),1e-14)
    translation_errors=[]; rotation_errors=[]
    for tip in ("X","Y","Z"):
        numeric=np.asarray(response["joint_displacements"][tip],float)
        translation_errors.append(float(np.linalg.norm(numeric[:3]-expected[tip]["translation"])) /
                                  max(float(np.linalg.norm(expected[tip]["translation"])),1e-14))
        rotation_errors.append(float(np.linalg.norm(numeric[3:]-expected[tip]["rotation"])) /
                               max(float(np.linalg.norm(expected[tip]["rotation"])),1e-14))
    max_error=max(translation_errors+rotation_errors)
    return {"benchmark":"ORTHOGONAL_THREE_ARM_SPACE_FRAME",
        "reference":"CLOSED_FORM_3D_CANTILEVER_AXIAL_BENDING_BEAM_THEORY",
        "max_relative_error":max_error,"relative_errors":errors,
        "tolerance":float(tolerance),"passed":max_error<=float(tolerance),
        "engineering_status":"REVIEW REQUIRED",
        "note":"Three orthogonal fixed-base arms, local-y tip loading, linear elastic prismatic Euler-Bernoulli beam theory."}


def refine_canonical_model(model: dict, subdivisions: int) -> dict:
    """Subdivide every canonical member into equal-length frame elements."""
    n=int(subdivisions)
    if n<1 or n>128:
        raise ValueError("subdivisions must be between 1 and 128.")
    joints=[dict(j) for j in model.get("joints",[])]
    joint_map={str(j["joint_id"]):j for j in joints}
    members=[]
    for source in model.get("members",[]):
        mid=str(source["member_id"])
        a=str(source["start_joint"]); b=str(source["end_joint"])
        if a not in joint_map or b not in joint_map:
            raise ValueError(f"{mid}: source member references an unknown joint.")
        p0=np.array([joint_map[a][k] for k in ("x_m","y_m","z_m")],float)
        p1=np.array([joint_map[b][k] for k in ("x_m","y_m","z_m")],float)
        if not np.all(np.isfinite(p0)) or not np.all(np.isfinite(p1)) or np.linalg.norm(p1-p0)<=1e-12:
            raise ValueError(f"{mid}: invalid source geometry.")
        previous=a
        for i in range(1,n):
            jid=f"{mid}__REFINE_{i:03d}"
            if jid in joint_map:
                raise ValueError(f"Generated joint ID collision: {jid}")
            p=p0+(p1-p0)*(i/n)
            node={"joint_id":jid,"x_m":float(p[0]),"y_m":float(p[1]),"z_m":float(p[2]),
                  "generated_by_refinement":True,"parent_member_id":mid}
            joints.append(node); joint_map[jid]=node
            segment=dict(source); segment["member_id"]=f"{mid}__E{i:03d}"
            segment["start_joint"]=previous; segment["end_joint"]=jid
            segment["parent_member_id"]=mid
            members.append(segment); previous=jid
        segment=dict(source); segment["member_id"]=f"{mid}__E{n:03d}"
        segment["start_joint"]=previous; segment["end_joint"]=b
        segment["parent_member_id"]=mid
        members.append(segment)
    return {"schema_version":model.get("schema_version","unknown"),
        "joints":joints,"members":members,
        "profile_catalog":[dict(p) for p in model.get("profile_catalog",[])],
        "refinement":{"subdivisions_per_original_member":n,"source_member_count":len(model.get("members",[])),
                      "refined_member_count":len(members),"method":"EQUAL_LENGTH_SUBDIVISION"},
        "engineering_status":"REVIEW REQUIRED"}


def run_automatic_refinement_study(model: dict, load_case_definitions: list[dict],
                                   restraints: dict, subdivision_levels=(1,2,4,8),
                                   station_levels=(21,41,81), tolerance=0.02):
    """Rebuild and re-solve each mesh level, then compare displacement/stress and station envelopes."""
    from engineering_validation.geometry.fem_advanced_stress import recover_member_force_diagrams
    levels=[]
    if len(station_levels)<2 or any(int(b)<=int(a) for a,b in zip(station_levels[:-1],station_levels[1:])):
        raise ValueError("station_levels must contain at least two strictly increasing station counts.")
    previous_level=0
    for subdivisions in subdivision_levels:
        subdivisions=int(subdivisions)
        if subdivisions<=previous_level:
            raise ValueError("subdivision_levels must be strictly increasing positive integers.")
        previous_level=subdivisions
        refined=refine_canonical_model(model,subdivisions)
        if len(refined["joints"])*6>1200:
            raise ValueError("Refined model exceeds the dense solver safety limit of 1200 DOFs; use a sparse solver workflow.")
        assembly=assemble_global_stiffness(refined)
        max_disp=0.0; max_stress=0.0; case_results=[]
        for definition in load_case_definitions:
            load=build_load_case(refined,assembly,definition)
            response=solve_load_case(assembly,load,restraints)
            disp=max((float(np.linalg.norm(np.asarray(v[:3],float))) for v in response["joint_displacements"].values()),default=0.0)
            max_disp=max(max_disp,disp)
            station_result={}
            for station_count in station_levels:
                diagrams=recover_member_force_diagrams(refined,assembly,response,load,stations=int(station_count))
                stress=max((max(x["max_von_mises_Pa"]) for x in diagrams),default=0.0)
                station_result[str(station_count)]=stress
                max_stress=max(max_stress,stress)
            case_results.append({"case_id":load["case_id"],"max_displacement_m":disp,
                                 "station_stress_max_Pa":station_result,
                                 "free_equilibrium_residual_ratio":response["free_equilibrium_residual_ratio"]})
        levels.append({"level":f"{len(levels)+1}: {int(subdivisions)} subdivisions/member",
            "subdivisions_per_member":int(subdivisions),"element_count":len(refined["members"]),
            "max_displacement_m":max_disp,"max_stress_pa":max_stress,
            "load_cases":case_results})
    mesh_comparison=convergence_audit(levels,quantity_keys=["max_displacement_m","max_stress_pa"],tolerance=tolerance)
    # Station convergence at the finest mesh, using identical solved mesh results at each station count.
    station_comparisons=[]
    if levels:
        finest=levels[-1]
        for case in finest["load_cases"]:
            for a,b in zip(station_levels[:-1],station_levels[1:]):
                va=case["station_stress_max_Pa"][str(a)]; vb=case["station_stress_max_Pa"][str(b)]
                station_comparisons.append({"case_id":case["case_id"],"from_stations":a,"to_stations":b,
                    "relative_change":abs(vb-va)/max(abs(vb),1e-15),
                    "passed":abs(vb-va)/max(abs(vb),1e-15)<=float(tolerance)})
    return {"mesh_levels":levels,"mesh_convergence":mesh_comparison,
        "station_convergence":{"comparisons":station_comparisons,
            "converged":bool(station_comparisons) and all(x["passed"] for x in station_comparisons),
            "tolerance":float(tolerance)},
        "engineering_status":"REVIEW REQUIRED",
        "note":"Every mesh level is rebuilt and re-solved. Station study uses the finest mesh solution and varies recovery station count."}
