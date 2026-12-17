"""Spanwise member-force recovery and elastic beam stress post-processing.

Uses the first-order Euler-Bernoulli frame element resultants. Stress estimates are
beam-section estimates, not shell/solid FE stresses or code resistance checks.
"""
from __future__ import annotations
import math
import numpy as np


def _section_shear_area(profile: dict, props: dict):
    shape=str(profile.get("section_shape","")).upper()
    if shape=="PIPE":
        do=float(profile["outer_diameter_m"]); t=float(profile["wall_thickness_m"])
        di=do-2*t
        return max(2*t*(do-t),1e-15), max(2*t*(do-t),1e-15)
    b=float(profile["section_width_m"]); h=float(profile["section_depth_m"])
    t=float(profile["wall_thickness_m"])
    # Approximate effective web areas for two principal shear directions.
    return max(2*t*(h-2*t),1e-15), max(2*t*(b-2*t),1e-15)


def _torsional_shear(profile: dict, props: dict, torque: float) -> float:
    shape=str(profile.get("section_shape","")).upper()
    if shape=="PIPE":
        return abs(torque)*(float(profile["outer_diameter_m"])/2)/props["J_m4"]
    b=float(profile["section_width_m"]); h=float(profile["section_depth_m"])
    t=float(profile["wall_thickness_m"])
    Am=(b-t)*(h-t)
    return abs(torque)/(2*Am*t)


def recover_member_force_diagrams(model: dict, assembly: dict, response: dict,
                                  load_case: dict | None=None, stations: int=41) -> list[dict]:
    """Recover N,Vy,Vz,T,My,Mz along each element from end actions and q_local(x)."""
    if stations<3 or stations>1001:
        raise ValueError("stations must be between 3 and 1001.")
    members={str(m["member_id"]):m for m in model["members"]}
    profiles={str(p["profile_id"]):p for p in model.get("profile_catalog",[])}
    qmap=(load_case or {}).get("element_distributed_load_local",{})
    output=[]
    for row in response["member_responses"]:
        mid=str(row["member_id"]); m=members[mid]
        e=next(x for x in assembly["element_data"] if x["member_id"]==mid)
        L=float(e["length_m"]); end=np.asarray(row["end_actions_local_N_Nm"],dtype=float).reshape(2,6)
        samples=qmap.get(mid,[])
        if samples:
            sx=np.asarray([x["x_over_L"] for x in samples],dtype=float)
            sq=np.asarray([x["q_local_N_per_m"] for x in samples],dtype=float)
            if (sq.shape!=(len(sx),3) or np.any(~np.isfinite(sx))
                    or np.any(~np.isfinite(sq)) or np.any(np.diff(sx)<=0)
                    or sx[0]<0.0 or sx[-1]>1.0):
                raise ValueError(f"{mid}: invalid distributed-load samples.")
        else:
            sx=np.array([0.,1.]); sq=np.zeros((2,3))
        xs=np.linspace(0.,1.,stations)
        qx=np.interp(xs,sx,sq[:,0]); qy=np.interp(xs,sx,sq[:,1]); qz=np.interp(xs,sx,sq[:,2])
        x=xs*L
        # Integrate each recovery interval in sub-intervals split at every
        # load knot. This preserves exact piecewise-linear load transitions
        # even when a ramp/plateau breakpoint is not a recovery station.
        N=np.zeros_like(x); Vy=np.zeros_like(x); Vz=np.zeros_like(x)
        Mz=np.zeros_like(x); My=np.zeros_like(x)
        N[0]=-end[0,0]; Vy[0]=-end[0,1]; Vz[0]=-end[0,2]
        Mz[0]=-end[0,5]; My[0]=-end[0,4]
        for i in range(1,len(x)):
            left=x[i-1]; right=x[i]
            cuts=np.concatenate(([left], sx[(sx*L>left+1e-12)&(sx*L<right-1e-12)]*L, [right]))
            for xa,xb in zip(cuts[:-1],cuts[1:]):
                h=xb-xa
                qa=np.asarray([np.interp(xa/L,sx,sq[:,j]) for j in range(3)])
                qb=np.asarray([np.interp(xb/L,sx,sq[:,j]) for j in range(3)])
                qm=0.5*(qa+qb)
                # q is linear on this sub-interval: trapezoidal force
                # integration is exact, and midpoint shear is exact.
                n_mid=N[i-1]-0.5*qa[0]*h-0.125*(qb[0]-qa[0])*h
                vy_mid=Vy[i-1]-0.5*(qa[1]+qm[1])*h
                vz_mid=Vz[i-1]-0.5*(qa[2]+qm[2])*h
                n_end=N[i-1]-0.5*(qa[0]+qb[0])*h
                vy_end=Vy[i-1]-0.5*(qa[1]+qb[1])*h
                vz_end=Vz[i-1]-0.5*(qa[2]+qb[2])*h
                # Simpson integrates the quadratic shear field exactly.
                Mz[i-1] -= 0.0
                Mz[i] = Mz[i-1] - (h/6.0)*(Vy[i-1]+4.0*vy_mid+vy_end)
                My[i] = My[i-1] + (h/6.0)*(Vz[i-1]+4.0*vz_mid+vz_end)
                N[i-1]=n_end
                Vy[i-1]=vy_end
                Vz[i-1]=vz_end
            # Carry interval-end result into the next station without
            # modifying the already recovered station at its left boundary.
            if i < len(x)-1:
                N[i]=N[i-1]; Vy[i]=Vy[i-1]; Vz[i]=Vz[i-1]
        # Torsion and axial force are constant/linear for the present load types.
        T=np.full_like(x,-end[0,3])
        profile=profiles.get(str(m.get("profile_id")),m)
        props=e["section_properties"]; A=props["area_m2"]; Iy=props["Iy_m4"]; Iz=props["Iz_m4"]
        shape=str(profile.get("section_shape","")).upper()
        if shape=="PIPE": cy=cz=float(profile["outer_diameter_m"])/2
        else: cy=float(profile["section_width_m"])/2; cz=float(profile["section_depth_m"])/2
        As_y,As_z=_section_shear_area(profile,props)
        normal=[]; shear=[]; vm=[]
        for i in range(len(x)):
            # Four extreme-fibre normal stresses include axial and biaxial bending.
            if shape=="PIPE":
                bending=math.hypot(My[i]*cz/Iy, Mz[i]*cy/Iz)
                sig=[N[i]/A+bending, N[i]/A-bending]
            else:
                sig=[N[i]/A + My[i]*cz/Iy + Mz[i]*cy/Iz,
                     N[i]/A + My[i]*cz/Iy - Mz[i]*cy/Iz,
                     N[i]/A - My[i]*cz/Iy + Mz[i]*cy/Iz,
                     N[i]/A - My[i]*cz/Iy - Mz[i]*cy/Iz]
            tau_v=max(1.5*abs(Vy[i])/As_y,1.5*abs(Vz[i])/As_z)
            tau_t=_torsional_shear(profile,props,T[i])
            tau=math.sqrt(tau_v**2+tau_t**2)
            normal.append(sig); shear.append(tau); vm.append([math.sqrt(s*s+3*tau*tau) for s in sig])
        output.append({"member_id":mid,"x_over_L":xs.tolist(),"x_m":x.tolist(),
            "N_N":N.tolist(),"Vy_N":Vy.tolist(),"Vz_N":Vz.tolist(),"T_Nm":T.tolist(),
            "My_Nm":My.tolist(),"Mz_Nm":Mz.tolist(),
            "normal_stress_corner_Pa":normal,"max_abs_normal_stress_Pa":[max(abs(v) for v in a) for a in normal],
            "estimated_max_shear_stress_Pa":shear,
            "von_mises_corner_Pa":vm,"max_von_mises_Pa":[max(v) for v in vm],
            "stress_method":"EB_BEAM_EXTREME_FIBRE_NORMAL_PLUS_APPROXIMATE_WEB_AND_TORSION_SHEAR",
            "engineering_status":"REVIEW REQUIRED"})
    return output


def deform_member_coordinates(model: dict, response: dict, scale_factor: float=1.0) -> dict:
    """Linearly interpolate joint translations along each member for visualization."""
    scale=float(scale_factor)
    if not math.isfinite(scale) or scale<0: raise ValueError("Displacement scale factor must be finite and nonnegative.")
    disp=response["joint_displacements"]
    result={}
    joints={str(j["joint_id"]):np.array([j["x_m"],j["y_m"],j["z_m"]],dtype=float) for j in model["joints"]}
    members={str(m["member_id"]):m for m in model["members"]}
    for mid,m in members.items():
        a,b=str(m["start_joint"]),str(m["end_joint"])
        ua=np.asarray(disp[a][:3],dtype=float); ub=np.asarray(disp[b][:3],dtype=float)
        result[mid]={"start":(joints[a]+scale*ua).tolist(),"end":(joints[b]+scale*ub).tolist()}
    return result
