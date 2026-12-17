"""Load-case generation and response recovery for the canonical 3D frame FEM.

SI units throughout. Load models are transparent preliminary engineering models;
they are not a substitute for project-specific load derivation or code combinations.
"""
from __future__ import annotations
import math
import numpy as np


def _finite(value, name):
    x=float(value)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be finite.")
    return x


def wave_number(period_s: float, depth_m: float, gravity: float=9.80665) -> float:
    T=float(period_s); h=float(depth_m); g=float(gravity)
    if T<=0 or h<=0 or g<=0 or not all(map(math.isfinite,(T,h,g))):
        raise ValueError("Wave period, depth and gravity must be finite and positive.")
    omega=2*math.pi/T
    k0=omega**2/g
    k=max(k0, omega/math.sqrt(g*h))
    for _ in range(100):
        kh=k*h
        tanh=math.tanh(kh)
        f=g*k*tanh-omega**2
        df=g*(tanh+kh*(1.0/math.cosh(min(kh,350))**2 if kh<350 else 0.0))
        if not math.isfinite(df) or df<=0:
            break
        step=f/df
        kn=max(1e-12,k-step)
        if abs(kn-k)<=1e-12*max(1.0,k):
            return kn
        k=kn
    if abs(g*k*math.tanh(k*h)-omega**2)>1e-8*omega**2:
        raise ValueError("Finite-depth wave-number iteration did not converge.")
    return k


def _consistent_local_load(q_local: np.ndarray, length: float, breakpoints=()) -> np.ndarray:
    """Integrate varying local distributed force, splitting at known discontinuities."""
    L=float(length)
    fe=np.zeros(12)
    # Twelve-point Gauss-Legendre integration on [0,1]. The higher order
    # resolves the nonlinear |u|u Morison drag term more accurately than
    # the former four-point rule for combined wave/current kinematics.
    points, gauss_weights=np.polynomial.legendre.leggauss(12)
    cuts=sorted({0.0,1.0,*[float(x) for x in breakpoints if 0.0<float(x)<1.0]})
    for left,right in zip(cuts[:-1],cuts[1:]):
        xis=left+(right-left)*0.5*(points+1.0)
        weights=(right-left)*0.5*gauss_weights
        for r,w in zip(xis,weights):
            q=np.asarray(q_local(r),dtype=float)
        if q.shape!=(3,) or not np.all(np.isfinite(q)):
            raise ValueError("Distributed load callback must return three finite local components.")
        N=np.zeros((3,12))
        # Axial linear interpolation.
        N[0,0]=1-r; N[0,6]=r
        # Local-y displacement and local-z rotation.
        N[1,[1,5,7,11]]=[1-3*r*r+2*r**3,L*(r-2*r*r+r**3),3*r*r-2*r**3,L*(-r*r+r**3)]
        # Local-z displacement and local-y rotation (sign convention).
        N[2,[2,4,8,10]]=[1-3*r*r+2*r**3,-L*(r-2*r*r+r**3),3*r*r-2*r**3,L*(-r*r+r**3)]
        fe += N.T@q*(w*L)
    return fe


def _member_profile_map(model):
    return {str(p.get("profile_id")):p for p in model.get("profile_catalog",[])}


def _member_width(profile):
    shape=str(profile.get("section_shape","")).upper()
    if shape=="PIPE":
        return float(profile["outer_diameter_m"])
    return max(float(profile["section_width_m"]),float(profile["section_depth_m"]))


def build_load_case(model: dict, assembly: dict, case: dict) -> dict:
    """Build nodal and consistent element loads for DEAD/LIVE/WIND/SEISMIC/WAVE."""
    kind=str(case.get("type","")).upper()
    allowed={"DEAD","LIVE","WIND","SEISMIC","WAVE_MORISON"}
    if kind not in allowed:
        raise ValueError(f"Unsupported load case type {kind!r}; expected {sorted(allowed)}.")
    joints=model["joints"]; members=model["members"]
    node_index=assembly["node_index"]
    xyz={str(j["joint_id"]):np.array([j["x_m"],j["y_m"],j["z_m"]],dtype=float) for j in joints}
    profiles=_member_profile_map(model)
    nodal={jid:np.zeros(6) for jid in node_index}
    element_local={}
    distributed_local={}
    g=9.80665
    direction=np.asarray(case.get("direction_global",[1.,0.,0.]),dtype=float)
    if direction.shape!=(3,) or not np.all(np.isfinite(direction)) or np.linalg.norm(direction)==0:
        raise ValueError("Global load direction must be a finite nonzero 3-vector.")
    direction=direction/np.linalg.norm(direction)
    live_q=None
    if kind=="LIVE":
        live_q=np.asarray(case.get("member_load_global_N_per_m",[0.,0.,0.]),dtype=float)
        if live_q.shape!=(3,) or not np.all(np.isfinite(live_q)):
            raise ValueError("LIVE member_load_global_N_per_m must have 3 finite values.")
    if kind=="WIND":
        rho=_finite(case.get("air_density_kg_m3",1.225),"air_density_kg_m3")
        speed=_finite(case.get("wind_speed_m_s",0),"wind_speed_m_s")
        cd=_finite(case.get("drag_coefficient",1.2),"drag_coefficient")
        if rho<=0 or speed<0 or cd<0:
            raise ValueError("Wind density must be positive; speed and Cd nonnegative.")
        pressure=0.5*rho*speed**2*cd
    if kind=="WAVE_MORISON":
        rho=_finite(case.get("water_density_kg_m3",1025),"water_density_kg_m3")
        cd=_finite(case.get("Cd",1.0),"Cd")
        cm=_finite(case.get("Cm",2.0),"Cm")
        depth=_finite(case.get("water_depth_m",0),"water_depth_m")
        H=_finite(case.get("wave_height_m",0),"wave_height_m")
        T=_finite(case.get("wave_period_s",0),"wave_period_s")
        current=_finite(case.get("current_speed_m_s",0),"current_speed_m_s")
        phase=_finite(case.get("phase_rad",0),"phase_rad")
        if rho<=0 or depth<=0 or H<0 or T<=0 or cd<0 or cm<0:
            raise ValueError("Wave inputs require rho>0, depth>0, H>=0, period>0, Cd/Cm>=0.")
        omega=2*math.pi/T; k=wave_number(T,depth)
        amp=H/2
    for m in members:
        mid=str(m["member_id"]); a=str(m["start_joint"]); b=str(m["end_joint"])
        element=next(e for e in assembly["element_data"] if e["member_id"]==mid)
        L=element["length_m"]; R=element["rotation_local_from_global"]
        profile=profiles.get(str(m.get("profile_id")),m)
        A=element["section_properties"]["area_m2"]
        rho_mat=_finite((m.get("material_properties") or {}).get("density_kg_m3",profile.get("density_kg_m3",7850.0)),f"{mid} material density")
        if rho_mat<=0:
            raise ValueError(f"{mid} material density must be positive.")
        p0,p1=xyz[a],xyz[b]
        axis=(p1-p0)/L
        def q_global(r):
            point=p0+r*(p1-p0)
            if kind=="DEAD":
                return np.array([0.,0.,-rho_mat*A*g])
            if kind=="LIVE":
                return live_q
            if kind=="WIND":
                transverse=direction-np.dot(direction,axis)*axis
                return pressure*_member_width(profile)*transverse
            if kind=="WAVE_MORISON":
                z=float(point[2]); swl=_finite(case.get("still_water_level_m",0.0),"still_water_level_m")
                rel=z-swl
                if rel>0 or rel < -depth:
                    return np.zeros(3)
                zrel=rel+depth
                ratio=math.cosh(min(k*zrel,350))/math.sinh(min(k*depth,350))
                u=amp*omega*ratio*math.cos(phase)+current
                acc=amp*omega**2*ratio*math.sin(phase)
                transverse=direction-np.dot(direction,axis)*axis
                d=_member_width(profile)
                area_proj=d
                drag=0.5*rho*cd*area_proj*abs(u)*u
                inertia=rho*cm*(math.pi*d*d/4.0)*acc
                return (drag+inertia)*transverse
            return np.zeros(3)
        integration_breakpoints=[]
        if kind=="WAVE_MORISON":
            swl=_finite(case.get("still_water_level_m",0.0),"still_water_level_m")
            bottom=swl-depth
            dz=float(p1[2]-p0[2])
            if abs(dz)>1e-14:
                for level in (bottom,swl):
                    crossing=(level-float(p0[2]))/dz
                    if 0.0<crossing<1.0:
                        integration_breakpoints.append(crossing)
        fe=_consistent_local_load(lambda r:R@q_global(r),L,integration_breakpoints)
        element_local[mid]=fe
        sample_x=np.linspace(0.0,1.0,81)
        distributed_local[mid]=[{"x_over_L":float(r),"q_local_N_per_m":(R@q_global(float(r))).tolist()} for r in sample_x]
    if kind=="SEISMIC":
        accel=_finite(case.get("ground_acceleration_m_s2",0),"ground_acceleration_m_s2")
        # Lump half of each member's mass to each end node, preserving model mass basis.
        for m in members:
            mid=str(m["member_id"]); e=next(x for x in assembly["element_data"] if x["member_id"]==mid)
            profile=profiles.get(str(m.get("profile_id")),m)
            mat=m.get("material_properties") or {}
            density=_finite(mat.get("density_kg_m3",profile.get("density_kg_m3",7850.0)),f"{mid} material density")
            if density<=0:
                raise ValueError(f"{mid} material density must be positive.")
            mass=density*e["section_properties"]["area_m2"]*e["length_m"]
            force=mass*accel*direction/2
            nodal[str(m["start_joint"])][:3]+=force
            nodal[str(m["end_joint"])][:3]+=force
    elif kind=="DEAD":
        # Consistent member self-weight loads generated above.
        pass
    # Explicit user-entered joint actions are additive to generated load
    # effects (e.g. equivalent-static seismic forces). Each joint action uses
    # [FX, FY, FZ, MX, MY, MZ] in global axes and SI units.
    manual_nodal=case.get("manual_nodal_loads",{})
    if not isinstance(manual_nodal,dict):
        raise ValueError("manual_nodal_loads must be a joint-to-six-component mapping.")
    for jid,values in manual_nodal.items():
        if str(jid) not in node_index:
            raise ValueError(f"Manual nodal load references unknown joint {jid}.")
        vector=np.asarray(values,dtype=float)
        if vector.shape!=(6,) or not np.all(np.isfinite(vector)):
            raise ValueError(f"{jid}: manual nodal action must have six finite components.")
        nodal[str(jid)]+=vector
    return {"case_id":str(case.get("case_id",kind)),"type":kind,
            "nodal_loads":{k:v.tolist() for k,v in nodal.items()},
            "element_loads_local":{k:v.tolist() for k,v in element_local.items()},
            "element_distributed_load_local":distributed_local,
            "assumptions":{"units":"SI","gravity_m_s2":g,"connection_end_assumption":"RIGID",
                "wave_theory":"LINEAR_AIRY_REGULAR_WAVE" if kind=="WAVE_MORISON" else None,
                "seismic_method":"EQUIVALENT_STATIC_LUMPED_MASS" if kind=="SEISMIC" else None},
            "engineering_status":"REVIEW REQUIRED"}


def solve_load_case(assembly: dict, load_case: dict, restraints: dict) -> dict:
    """Solve one load case including consistent element loads; recover member end actions."""
    K=np.asarray(assembly["K_global_N_per_m"],dtype=float); n=int(assembly["dof_count"])
    F=np.zeros(n); node_index=assembly["node_index"]
    for jid,values in load_case.get("nodal_loads",{}).items():
        if jid not in node_index: raise ValueError(f"Load references unknown joint {jid}.")
        v=np.asarray(values,dtype=float)
        if v.shape!=(6,) or not np.all(np.isfinite(v)): raise ValueError(f"{jid}: nodal action must have six finite components.")
        F[node_index[jid]*6:node_index[jid]*6+6]+=v
    element_by_id={e["member_id"]:e for e in assembly["element_data"]}
    for mid,values in load_case.get("element_loads_local",{}).items():
        if mid not in element_by_id: raise ValueError(f"Element load references unknown member {mid}.")
        e=element_by_id[mid]; fl=np.asarray(values,dtype=float)
        if fl.shape!=(12,) or not np.all(np.isfinite(fl)): raise ValueError(f"{mid}: consistent element load must have 12 finite values.")
        R=e["rotation_local_from_global"]; T=np.zeros((12,12))
        for off in (0,3,6,9): T[off:off+3,off:off+3]=R
        dofs=e["dofs"]; F[dofs]+=T.T@fl
    fixed=set()
    for jid,flags in restraints.items():
        if jid not in node_index or len(flags)!=6:
            raise ValueError(f"{jid}: invalid restraint definition.")
        if any(not isinstance(v,(bool,np.bool_)) for v in flags):
            raise ValueError(f"{jid}: restraint flags must be Boolean.")
        fixed.update(node_index[jid]*6+i for i,v in enumerate(flags) if v)
    free=np.array([i for i in range(n) if i not in fixed],dtype=int)
    U=np.zeros(n)
    if free.size:
        try: U[free]=np.linalg.solve(K[np.ix_(free,free)],F[free])
        except np.linalg.LinAlgError as exc: raise ValueError("Singular free stiffness matrix: model unstable or insufficiently restrained.") from exc
    Rglob=K@U-F
    residual=float(np.linalg.norm(Rglob[free])/max(1.0,float(np.linalg.norm(F)))) if free.size else 0.0
    responses=[]
    for mid,e in element_by_id.items():
        T=np.zeros((12,12)); rot=e["rotation_local_from_global"]
        for off in (0,3,6,9): T[off:off+3,off:off+3]=rot
        ul=T@U[e["dofs"]]
        fl=np.asarray(load_case.get("element_loads_local",{}).get(mid,np.zeros(12)),dtype=float)
        end_force=e["local_stiffness"]@ul-fl
        responses.append({"member_id":mid,"end_actions_local_N_Nm":end_force.tolist(),
                          "engineering_status":"REVIEW REQUIRED"})
    return {"case_id":load_case.get("case_id"),"joint_displacements":{jid:U[i*6:(i+1)*6].tolist() for jid,i in node_index.items()},
            "support_reactions":{jid:Rglob[i*6:(i+1)*6].tolist() for jid,i in node_index.items() if any(i*6+j in fixed for j in range(6))},
            "member_responses":responses,"free_equilibrium_residual_ratio":residual,
            "solver":"LINEAR_STATIC_3D_FRAME_WITH_CONSISTENT_MEMBER_LOADS","engineering_status":"REVIEW REQUIRED"}


def combine_load_cases(results: list[dict], factors: list[float], combination_id: str, load_cases: list[dict] | None=None) -> dict:
    """Linear algebraic superposition of compatible static results only."""
    if not results or len(results)!=len(factors): raise ValueError("Provide matching nonempty results and factors.")
    f=np.asarray(factors,dtype=float)
    if not np.all(np.isfinite(f)): raise ValueError("Combination factors must be finite.")
    joint_ids=set(results[0]["joint_displacements"]); member_ids={x["member_id"] for x in results[0]["member_responses"]}
    if any(set(r["joint_displacements"])!=joint_ids or {x["member_id"] for x in r["member_responses"]}!=member_ids for r in results):
        raise ValueError("All cases in a combination must have identical joint and member sets.")
    disp={j:(sum(f[i]*np.asarray(results[i]["joint_displacements"][j],dtype=float) for i in range(len(results)))).tolist() for j in joint_ids}
    response=[]
    for mid in member_ids:
        vals=sum(f[i]*np.asarray(next(x for x in results[i]["member_responses"] if x["member_id"]==mid)["end_actions_local_N_Nm"],dtype=float) for i in range(len(results)))
        response.append({"member_id":mid,"end_actions_local_N_Nm":vals.tolist(),"engineering_status":"REVIEW REQUIRED"})
    combined_loads={}
    if load_cases is not None:
        if len(load_cases)!=len(results):
            raise ValueError("Load-case definitions must match result count.")
        mids=set(load_cases[0].get("element_distributed_load_local",{}))
        if any(set(x.get("element_distributed_load_local",{}))!=mids for x in load_cases):
            raise ValueError("Distributed-load member sets must match for combination.")
        for mid in mids:
            samples=load_cases[0]["element_distributed_load_local"][mid]
            combined=[]
            for si,sample in enumerate(samples):
                q=sum(f[i]*np.asarray(load_cases[i]["element_distributed_load_local"][mid][si]["q_local_N_per_m"],dtype=float) for i in range(len(load_cases)))
                combined.append({"x_over_L":sample["x_over_L"],"q_local_N_per_m":q.tolist()})
            combined_loads[mid]=combined
    return {"case_id":combination_id,"joint_displacements":disp,"member_responses":response,
            "element_distributed_load_local":combined_loads,
            "combination_factors":f.tolist(),"combination_method":"LINEAR_ELASTIC_SUPERPOSITION",
            "engineering_status":"REVIEW REQUIRED"}


def member_stress_envelope(model: dict, assembly: dict, response: dict) -> list[dict]:
    """End-section elastic axial+bending stress at idealized extreme fibers; not a spanwise envelope."""
    profiles=_member_profile_map(model); members={str(m["member_id"]):m for m in model["members"]}
    out=[]
    for row in response["member_responses"]:
        m=members[row["member_id"]]; profile=profiles.get(str(m.get("profile_id")),m)
        e=next(x for x in assembly["element_data"] if x["member_id"]==row["member_id"])
        A=e["section_properties"]["area_m2"]; Iy=e["section_properties"]["Iy_m4"]; Iz=e["section_properties"]["Iz_m4"]
        shape=str(profile.get("section_shape","")).upper()
        if shape=="PIPE": cy=cz=float(profile["outer_diameter_m"])/2
        else: cy=float(profile["section_width_m"])/2; cz=float(profile["section_depth_m"])/2
        end=np.asarray(row["end_actions_local_N_Nm"],dtype=float).reshape(2,6)
        max_abs=0.0; max_signed=0.0
        for action in end:
            N=action[0]; My=action[4]; Mz=action[5]
            vals=[N/A + My*cz/Iy + Mz*cy/Iz, N/A + My*cz/Iy - Mz*cy/Iz,
                  N/A - My*cz/Iy + Mz*cy/Iz, N/A - My*cz/Iy - Mz*cy/Iz]
            local=max(vals,key=abs)
            if abs(local)>max_abs: max_abs=abs(local); max_signed=local
        out.append({"member_id":row["member_id"],"max_abs_axial_bending_stress_pa":max_abs,
                    "governing_signed_stress_pa":max_signed,"stress_MPa":max_abs/1e6,
                    "stress_method":"END_SECTION_ELASTIC_AXIAL_PLUS_BIAXIAL_BENDING_EXTREME_FIBERS",
                    "engineering_status":"REVIEW REQUIRED"})
    return out        return fe


def _member_profile_map(model):
    return {str(p.get("profile_id")):p for p in model.get("profile_catalog",[])}


def _member_width(profile):
    shape=str(profile.get("section_shape","")).upper()
    if shape=="PIPE":
        return float(profile["outer_diameter_m"])
    return max(float(profile["section_width_m"]),float(profile["section_depth_m"]))


def build_load_case(model: dict, assembly: dict, case: dict) -> dict:
    """Build nodal and consistent element loads for DEAD/LIVE/WIND/SEISMIC/WAVE."""
    kind=str(case.get("type","")).upper()
    allowed={"DEAD","LIVE","WIND","SEISMIC","WAVE_MORISON"}
    if kind not in allowed:
        raise ValueError(f"Unsupported load case type {kind!r}; expected {sorted(allowed)}.")
    joints=model["joints"]; members=model["members"]
    node_index=assembly["node_index"]
    xyz={str(j["joint_id"]):np.array([j["x_m"],j["y_m"],j["z_m"]],dtype=float) for j in joints}
    profiles=_member_profile_map(model)
    nodal={jid:np.zeros(6) for jid in node_index}
    element_local={}
    distributed_local={}
    g=9.80665
    direction=np.asarray(case.get("direction_global",[1.,0.,0.]),dtype=float)
    if direction.shape!=(3,) or not np.all(np.isfinite(direction)) or np.linalg.norm(direction)==0:
        raise ValueError("Global load direction must be a finite nonzero 3-vector.")
    direction=direction/np.linalg.norm(direction)
    live_q=None
    if kind=="LIVE":
        live_q=np.asarray(case.get("member_load_global_N_per_m",[0.,0.,0.]),dtype=float)
        if live_q.shape!=(3,) or not np.all(np.isfinite(live_q)):
            raise ValueError("LIVE member_load_global_N_per_m must have 3 finite values.")
    if kind=="WIND":
        rho=_finite(case.get("air_density_kg_m3",1.225),"air_density_kg_m3")
        speed=_finite(case.get("wind_speed_m_s",0),"wind_speed_m_s")
        cd=_finite(case.get("drag_coefficient",1.2),"drag_coefficient")
        if rho<=0 or speed<0 or cd<0:
            raise ValueError("Wind density must be positive; speed and Cd nonnegative.")
        pressure=0.5*rho*speed**2*cd
    if kind=="WAVE_MORISON":
        rho=_finite(case.get("water_density_kg_m3",1025),"water_density_kg_m3")
        cd=_finite(case.get("Cd",1.0),"Cd")
        cm=_finite(case.get("Cm",2.0),"Cm")
        depth=_finite(case.get("water_depth_m",0),"water_depth_m")
        H=_finite(case.get("wave_height_m",0),"wave_height_m")
        T=_finite(case.get("wave_period_s",0),"wave_period_s")
        current=_finite(case.get("current_speed_m_s",0),"current_speed_m_s")
        phase=_finite(case.get("phase_rad",0),"phase_rad")
        if rho<=0 or depth<=0 or H<0 or T<=0 or cd<0 or cm<0:
            raise ValueError("Wave inputs require rho>0, depth>0, H>=0, period>0, Cd/Cm>=0.")
        omega=2*math.pi/T; k=wave_number(T,depth)
        amp=H/2
    for m in members:
        mid=str(m["member_id"]); a=str(m["start_joint"]); b=str(m["end_joint"])
        element=next(e for e in assembly["element_data"] if e["member_id"]==mid)
        L=element["length_m"]; R=element["rotation_local_from_global"]
        profile=profiles.get(str(m.get("profile_id")),m)
        A=element["section_properties"]["area_m2"]
        rho_mat=_finite((m.get("material_properties") or {}).get("density_kg_m3",profile.get("density_kg_m3",7850.0)),f"{mid} material density")
        if rho_mat<=0:
            raise ValueError(f"{mid} material density must be positive.")
        p0,p1=xyz[a],xyz[b]
        axis=(p1-p0)/L
        def q_global(r):
            point=p0+r*(p1-p0)
            if kind=="DEAD":
                return np.array([0.,0.,-rho_mat*A*g])
            if kind=="LIVE":
                return live_q
            if kind=="WIND":
                transverse=direction-np.dot(direction,axis)*axis
                return pressure*_member_width(profile)*transverse
            if kind=="WAVE_MORISON":
                z=float(point[2]); swl=_finite(case.get("still_water_level_m",0.0),"still_water_level_m")
                rel=z-swl
                if rel>0 or rel < -depth:
                    return np.zeros(3)
                zrel=rel+depth
                ratio=math.cosh(min(k*zrel,350))/math.sinh(min(k*depth,350))
                u=amp*omega*ratio*math.cos(phase)+current
                acc=amp*omega**2*ratio*math.sin(phase)
                transverse=direction-np.dot(direction,axis)*axis
                d=_member_width(profile)
                area_proj=d
                drag=0.5*rho*cd*area_proj*abs(u)*u
                inertia=rho*cm*(math.pi*d*d/4.0)*acc
                return (drag+inertia)*transverse
            return np.zeros(3)
        fe=_consistent_local_load(lambda r:R@q_global(r),L)
        element_local[mid]=fe
        sample_x=np.linspace(0.0,1.0,81)
        distributed_local[mid]=[{"x_over_L":float(r),"q_local_N_per_m":(R@q_global(float(r))).tolist()} for r in sample_x]
    if kind=="SEISMIC":
        accel=_finite(case.get("ground_acceleration_m_s2",0),"ground_acceleration_m_s2")
        # Lump half of each member's mass to each end node, preserving model mass basis.
        for m in members:
            mid=str(m["member_id"]); e=next(x for x in assembly["element_data"] if x["member_id"]==mid)
            profile=profiles.get(str(m.get("profile_id")),m)
            mat=m.get("material_properties") or {}
            density=_finite(mat.get("density_kg_m3",profile.get("density_kg_m3",7850.0)),f"{mid} material density")
            if density<=0:
                raise ValueError(f"{mid} material density must be positive.")
            mass=density*e["section_properties"]["area_m2"]*e["length_m"]
            force=mass*accel*direction/2
            nodal[str(m["start_joint"])][:3]+=force
            nodal[str(m["end_joint"])][:3]+=force
    elif kind=="DEAD":
        # Consistent member self-weight loads generated above.
        pass
    # Explicit user-entered joint actions are additive to generated load
    # effects (e.g. equivalent-static seismic forces). Each joint action uses
    # [FX, FY, FZ, MX, MY, MZ] in global axes and SI units.
    manual_nodal=case.get("manual_nodal_loads",{})
    if not isinstance(manual_nodal,dict):
        raise ValueError("manual_nodal_loads must be a joint-to-six-component mapping.")
    for jid,values in manual_nodal.items():
        if str(jid) not in node_index:
            raise ValueError(f"Manual nodal load references unknown joint {jid}.")
        vector=np.asarray(values,dtype=float)
        if vector.shape!=(6,) or not np.all(np.isfinite(vector)):
            raise ValueError(f"{jid}: manual nodal action must have six finite components.")
        nodal[str(jid)]+=vector
    return {"case_id":str(case.get("case_id",kind)),"type":kind,
            "nodal_loads":{k:v.tolist() for k,v in nodal.items()},
            "element_loads_local":{k:v.tolist() for k,v in element_local.items()},
            "element_distributed_load_local":distributed_local,
            "assumptions":{"units":"SI","gravity_m_s2":g,"connection_end_assumption":"RIGID",
                "wave_theory":"LINEAR_AIRY_REGULAR_WAVE" if kind=="WAVE_MORISON" else None,
                "seismic_method":"EQUIVALENT_STATIC_LUMPED_MASS" if kind=="SEISMIC" else None},
            "engineering_status":"REVIEW REQUIRED"}


def solve_load_case(assembly: dict, load_case: dict, restraints: dict) -> dict:
    """Solve one load case including consistent element loads; recover member end actions."""
    K=np.asarray(assembly["K_global_N_per_m"],dtype=float); n=int(assembly["dof_count"])
    F=np.zeros(n); node_index=assembly["node_index"]
    for jid,values in load_case.get("nodal_loads",{}).items():
        if jid not in node_index: raise ValueError(f"Load references unknown joint {jid}.")
        v=np.asarray(values,dtype=float)
        if v.shape!=(6,) or not np.all(np.isfinite(v)): raise ValueError(f"{jid}: nodal action must have six finite components.")
        F[node_index[jid]*6:node_index[jid]*6+6]+=v
    element_by_id={e["member_id"]:e for e in assembly["element_data"]}
    for mid,values in load_case.get("element_loads_local",{}).items():
        if mid not in element_by_id: raise ValueError(f"Element load references unknown member {mid}.")
        e=element_by_id[mid]; fl=np.asarray(values,dtype=float)
        if fl.shape!=(12,) or not np.all(np.isfinite(fl)): raise ValueError(f"{mid}: consistent element load must have 12 finite values.")
        R=e["rotation_local_from_global"]; T=np.zeros((12,12))
        for off in (0,3,6,9): T[off:off+3,off:off+3]=R
        dofs=e["dofs"]; F[dofs]+=T.T@fl
    fixed=set()
    for jid,flags in restraints.items():
        if jid not in node_index or len(flags)!=6:
            raise ValueError(f"{jid}: invalid restraint definition.")
        if any(not isinstance(v,(bool,np.bool_)) for v in flags):
            raise ValueError(f"{jid}: restraint flags must be Boolean.")
        fixed.update(node_index[jid]*6+i for i,v in enumerate(flags) if v)
    free=np.array([i for i in range(n) if i not in fixed],dtype=int)
    U=np.zeros(n)
    if free.size:
        try: U[free]=np.linalg.solve(K[np.ix_(free,free)],F[free])
        except np.linalg.LinAlgError as exc: raise ValueError("Singular free stiffness matrix: model unstable or insufficiently restrained.") from exc
    Rglob=K@U-F
    residual=float(np.linalg.norm(Rglob[free])/max(1.0,float(np.linalg.norm(F)))) if free.size else 0.0
    responses=[]
    for mid,e in element_by_id.items():
        T=np.zeros((12,12)); rot=e["rotation_local_from_global"]
        for off in (0,3,6,9): T[off:off+3,off:off+3]=rot
        ul=T@U[e["dofs"]]
        fl=np.asarray(load_case.get("element_loads_local",{}).get(mid,np.zeros(12)),dtype=float)
        end_force=e["local_stiffness"]@ul-fl
        responses.append({"member_id":mid,"end_actions_local_N_Nm":end_force.tolist(),
                          "engineering_status":"REVIEW REQUIRED"})
    return {"case_id":load_case.get("case_id"),"joint_displacements":{jid:U[i*6:(i+1)*6].tolist() for jid,i in node_index.items()},
            "support_reactions":{jid:Rglob[i*6:(i+1)*6].tolist() for jid,i in node_index.items() if any(i*6+j in fixed for j in range(6))},
            "member_responses":responses,"free_equilibrium_residual_ratio":residual,
            "solver":"LINEAR_STATIC_3D_FRAME_WITH_CONSISTENT_MEMBER_LOADS","engineering_status":"REVIEW REQUIRED"}


def combine_load_cases(results: list[dict], factors: list[float], combination_id: str, load_cases: list[dict] | None=None) -> dict:
    """Linear algebraic superposition of compatible static results only."""
    if not results or len(results)!=len(factors): raise ValueError("Provide matching nonempty results and factors.")
    f=np.asarray(factors,dtype=float)
    if not np.all(np.isfinite(f)): raise ValueError("Combination factors must be finite.")
    joint_ids=set(results[0]["joint_displacements"]); member_ids={x["member_id"] for x in results[0]["member_responses"]}
    if any(set(r["joint_displacements"])!=joint_ids or {x["member_id"] for x in r["member_responses"]}!=member_ids for r in results):
        raise ValueError("All cases in a combination must have identical joint and member sets.")
    disp={j:(sum(f[i]*np.asarray(results[i]["joint_displacements"][j],dtype=float) for i in range(len(results)))).tolist() for j in joint_ids}
    response=[]
    for mid in member_ids:
        vals=sum(f[i]*np.asarray(next(x for x in results[i]["member_responses"] if x["member_id"]==mid)["end_actions_local_N_Nm"],dtype=float) for i in range(len(results)))
        response.append({"member_id":mid,"end_actions_local_N_Nm":vals.tolist(),"engineering_status":"REVIEW REQUIRED"})
    combined_loads={}
    if load_cases is not None:
        if len(load_cases)!=len(results):
            raise ValueError("Load-case definitions must match result count.")
        mids=set(load_cases[0].get("element_distributed_load_local",{}))
        if any(set(x.get("element_distributed_load_local",{}))!=mids for x in load_cases):
            raise ValueError("Distributed-load member sets must match for combination.")
        for mid in mids:
            samples=load_cases[0]["element_distributed_load_local"][mid]
            combined=[]
            for si,sample in enumerate(samples):
                q=sum(f[i]*np.asarray(load_cases[i]["element_distributed_load_local"][mid][si]["q_local_N_per_m"],dtype=float) for i in range(len(load_cases)))
                combined.append({"x_over_L":sample["x_over_L"],"q_local_N_per_m":q.tolist()})
            combined_loads[mid]=combined
    return {"case_id":combination_id,"joint_displacements":disp,"member_responses":response,
            "element_distributed_load_local":combined_loads,
            "combination_factors":f.tolist(),"combination_method":"LINEAR_ELASTIC_SUPERPOSITION",
            "engineering_status":"REVIEW REQUIRED"}


def member_stress_envelope(model: dict, assembly: dict, response: dict) -> list[dict]:
    """End-section elastic axial+bending stress at idealized extreme fibers; not a spanwise envelope."""
    profiles=_member_profile_map(model); members={str(m["member_id"]):m for m in model["members"]}
    out=[]
    for row in response["member_responses"]:
        m=members[row["member_id"]]; profile=profiles.get(str(m.get("profile_id")),m)
        e=next(x for x in assembly["element_data"] if x["member_id"]==row["member_id"])
        A=e["section_properties"]["area_m2"]; Iy=e["section_properties"]["Iy_m4"]; Iz=e["section_properties"]["Iz_m4"]
        shape=str(profile.get("section_shape","")).upper()
        if shape=="PIPE": cy=cz=float(profile["outer_diameter_m"])/2
        else: cy=float(profile["section_width_m"])/2; cz=float(profile["section_depth_m"])/2
        end=np.asarray(row["end_actions_local_N_Nm"],dtype=float).reshape(2,6)
        max_abs=0.0; max_signed=0.0
        for action in end:
            N=action[0]; My=action[4]; Mz=action[5]
            vals=[N/A + My*cz/Iy + Mz*cy/Iz, N/A + My*cz/Iy - Mz*cy/Iz,
                  N/A - My*cz/Iy + Mz*cy/Iz, N/A - My*cz/Iy - Mz*cy/Iz]
            local=max(vals,key=abs)
            if abs(local)>max_abs: max_abs=abs(local); max_signed=local
        out.append({"member_id":row["member_id"],"max_abs_axial_bending_stress_pa":max_abs,
                    "governing_signed_stress_pa":max_signed,"stress_MPa":max_abs/1e6,
                    "stress_method":"END_SECTION_ELASTIC_AXIAL_PLUS_BIAXIAL_BENDING_EXTREME_FIBERS",
                    "engineering_status":"REVIEW REQUIRED"})
    return out
