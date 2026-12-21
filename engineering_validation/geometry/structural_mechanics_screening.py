"""General mechanics screening and offshore tubular diagnostics.

These calculations are mechanics-level estimates, NOT API RP 2A or AISC code checks.
All inputs/outputs use SI units. No resistance factors or code acceptance criteria
are inferred. Every result remains REVIEW REQUIRED.
"""
from __future__ import annotations
import math
from engineering_validation.geometry.fem_frame import section_properties


def _positive(value, name):
    x=float(value)
    if not math.isfinite(x) or x<=0:
        raise ValueError(f"{name} must be finite and positive.")
    return x


def _nonnegative(value, name):
    x=float(value)
    if not math.isfinite(x) or x<0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return x


def mechanics_member_screen(member, profile, actions, effective_length_factor=1.0):
    """Gross-section yield/Euler/elastic estimates; deliberately not a code interaction."""
    props=section_properties(profile)
    mat=member.get("material_properties") or profile
    fy=_positive(mat.get("fy_mpa",profile.get("fy_mpa")),"fy_mpa")*1e6
    fu_raw=mat.get("fu_mpa",profile.get("fu_mpa"))
    E=_positive(mat.get("elastic_modulus_mpa",profile.get("elastic_modulus_mpa",200000.0)),"elastic_modulus_mpa")*1e6
    A=props["area_m2"]; Iy=props["Iy_m4"]; Iz=props["Iz_m4"]
    L=_positive(member.get("length_m",member.get("length")),"member length")
    K=_positive(effective_length_factor,"effective_length_factor")
    rx=math.sqrt(Iy/A); ry=math.sqrt(Iz/A)
    rmin=min(rx,ry); slender=K*L/rmin
    p_y=A*fy
    p_e_y=math.pi**2*E*Iy/(K*L)**2
    p_e_z=math.pi**2*E*Iz/(K*L)**2
    p_e=min(p_e_y,p_e_z)
    # Elastic section moduli from gross extreme-fibre dimensions.
    if str(profile.get("section_shape","")).upper()=="PIPE":
        c=float(profile["outer_diameter_m"])/2
        S_y=Iy/c; S_z=Iz/c
    else:
        S_y=Iy/(float(profile["section_depth_m"])/2)
        S_z=Iz/(float(profile["section_width_m"])/2)
    m_y=fy*S_y; m_z=fy*S_z
    tension=_nonnegative(actions.get("tension_N",0.0),"tension_N")
    compression=_nonnegative(actions.get("compression_N",0.0),"compression_N")
    my=_nonnegative(actions.get("My_Nm",0.0),"My_Nm")
    mz=_nonnegative(actions.get("Mz_Nm",0.0),"Mz_Nm")
    shear=_nonnegative(actions.get("shear_N",0.0),"shear_N")
    torque=_nonnegative(actions.get("torque_Nm",0.0),"torque_Nm")
    gross_yield_ratio=tension/p_y
    rupture=None
    if fu_raw is not None and actions.get("net_area_m2") is not None:
        fu=_positive(fu_raw,"fu_mpa")*1e6
        an=_positive(actions["net_area_m2"],"net_area_m2")
        rupture={"nominal_net_section_rupture_N":fu*an,
                 "ratio":tension/(fu*an),
                 "basis":"Fu * explicitly supplied net area; no shear-lag or code factors"}
    compression_ratio=compression/min(p_y,p_e)
    flexure_ratio=my/m_y+mz/m_z
    shear_avg=shear/A
    torsion_shear=torque*(float(profile["outer_diameter_m"])/2)/props["J_m4"] if str(profile.get("section_shape","")).upper()=="PIPE" else None
    # Linear sum is only a conservative bookkeeping indicator, not a code interaction equation.
    interaction=gross_yield_ratio+compression_ratio+flexure_ratio
    return {
      "member_id":str(member.get("member_id","")),
      "classification":"GENERAL_MECHANICS_SCREEN_NOT_CODE_CHECK",
      "section_properties":props,"slenderness_KL_over_r":slender,
      "gross_tension_yield_capacity_N":p_y,"gross_tension_yield_ratio":gross_yield_ratio,
      "net_section_rupture":rupture,
      "gross_compression_yield_load_N":p_y,
      "elastic_euler_buckling_load_about_y_N":p_e_y,
      "elastic_euler_buckling_load_about_z_N":p_e_z,
      "elastic_euler_buckling_load_governing_N":p_e,
      "compression_screening_capacity_N":min(p_y,p_e),
      "compression_screening_ratio":compression_ratio,
      "elastic_yield_moment_about_y_Nm":m_y,
      "elastic_yield_moment_about_z_Nm":m_z,
      "flexure_elastic_yield_ratio_sum":flexure_ratio,
      "average_shear_stress_Pa":shear_avg,
      "average_shear_von_mises_yield_ratio":math.sqrt(3)*shear_avg/fy,
      "torsional_shear_estimate_Pa":torsion_shear,
      "screening_interaction_sum_not_code_equation":interaction,
      "engineering_status":"REVIEW REQUIRED",
      "limitations":[
        "No LRFD resistance factors or allowable-stress factors.",
        "Euler elastic buckling only; no inelastic column curve, imperfections, residual stress or code effective-length provisions.",
        "Gross-section yield only unless explicit net area and Fu are supplied; no shear-lag or connection deductions.",
        "Elastic first-yield flexure only; no local or lateral-torsional buckling, plastic redistribution or section classification.",
        "Average shear estimate only; no web/flange shear distribution or shear-bending interaction.",
        "The linear interaction sum is not an API RP 2A or AISC interaction equation.",
        "No P-Delta, fatigue, fracture, corrosion allowance or connection resistance."
      ]}


def tubular_member_diagnostics(profile, internal_pressure_pa=0.0, external_pressure_pa=0.0):
    """Thin-wall stress diagnostics and D/t descriptor; not tubular member capacity."""
    if str(profile.get("section_shape","")).upper()!="PIPE":
        raise ValueError("Tubular diagnostics require a PIPE profile.")
    d=_positive(profile.get("outer_diameter_m"),"outer_diameter_m")
    t=_positive(profile.get("wall_thickness_m"),"wall_thickness_m")
    if 2*t>=d:
        raise ValueError("PIPE requires outer diameter greater than twice wall thickness.")
    pi=_nonnegative(internal_pressure_pa,"internal_pressure_pa")
    pe=_nonnegative(external_pressure_pa,"external_pressure_pa")
    di=d-2*t
    # Thin-wall membrane expressions based on mean diameter; explicitly diagnostic only.
    dm=d-t
    hoop=pi*dm/(2*t)
    longitudinal=pi*dm/(4*t)
    differential=pe-pi
    return {
      "outer_diameter_m":d,"wall_thickness_m":t,"inner_diameter_m":di,
      "diameter_to_thickness_D_over_t":d/t,
      "internal_pressure_hoop_stress_estimate_Pa":hoop,
      "internal_pressure_longitudinal_stress_estimate_Pa":longitudinal,
      "external_minus_internal_pressure_Pa":differential,
      "external_pressure_collapse_check":"NOT_IMPLEMENTED",
      "local_buckling_check":"NOT_IMPLEMENTED",
      "api_rp_2a_status":"BLOCKED_NOT_IMPLEMENTED",
      "engineering_status":"REVIEW REQUIRED",
      "limitations":["Thin-wall membrane stress approximation only; no thick-cylinder solution.",
        "No hydrostatic collapse, ovality, fabrication tolerance, corrosion, combined loading or API resistance factors.",
        "D/t is descriptive and is not classified as acceptable/unacceptable."]}


def tubular_joint_geometry_diagnostics(chord_profile, brace_profile, brace_angle_deg, gap_m=None):
    """Dimensionless tubular-joint geometry descriptors; no API joint strength equation."""
    if str(chord_profile.get("section_shape","")).upper()!="PIPE" or str(brace_profile.get("section_shape","")).upper()!="PIPE":
        raise ValueError("Tubular joint geometry requires PIPE chord and brace profiles.")
    dc=_positive(chord_profile.get("outer_diameter_m"),"chord OD")
    tc=_positive(chord_profile.get("wall_thickness_m"),"chord thickness")
    db=_positive(brace_profile.get("outer_diameter_m"),"brace OD")
    tb=_positive(brace_profile.get("wall_thickness_m"),"brace thickness")
    angle=float(brace_angle_deg)
    if not math.isfinite(angle) or not 0<angle<=90:
        raise ValueError("brace_angle_deg must be in the interval (0, 90].")
    gap=None if gap_m is None else float(gap_m)
    if gap is not None and (not math.isfinite(gap) or gap<0):
        raise ValueError("gap_m must be finite and non-negative.")
    beta=db/dc
    gamma=dc/(2*tc)
    tau=tb/tc
    return {"chord_D_over_2t":gamma,"brace_to_chord_diameter_ratio_beta":beta,
      "brace_to_chord_thickness_ratio_tau":tau,"brace_angle_deg":angle,
      "gap_m":gap,"gap_over_chord_diameter":None if gap is None else gap/dc,
      "joint_strength_check":"NOT_IMPLEMENTED",
      "api_rp_2a_status":"BLOCKED_NOT_IMPLEMENTED",
      "engineering_status":"REVIEW REQUIRED",
      "note":"Geometry descriptors only; no joint classification limits or strength equations are asserted."}


API_RP_2A_CLAUSE_TRACEABILITY = [
 {"topic":"Design basis and applicability","clause_reference":None,"required_source":"Licensed API RP 2A-LRFD:2019(R2024) text and project design basis","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Material properties and resistance factors","clause_reference":None,"required_source":"Licensed standard, adopted material specifications and project amendments","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Tubular member tension and compression","clause_reference":None,"required_source":"Licensed standard clauses, equations, limits and commentary as applicable","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Tubular member bending and shear","clause_reference":None,"required_source":"Licensed standard clauses, interaction provisions and applicability limits","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Tubular member local/global buckling","clause_reference":None,"required_source":"Licensed standard stability provisions and fabrication assumptions","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Combined axial force and bending","clause_reference":None,"required_source":"Licensed standard interaction equations and resistance factors","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Tubular joint strength","clause_reference":None,"required_source":"Licensed tubular-joint provisions, joint geometry limits and load definitions","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Hydrostatic/external pressure","clause_reference":None,"required_source":"Licensed offshore tubular pressure/collapse provisions and boundary conditions","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
 {"topic":"Load combinations and design situations","clause_reference":None,"required_source":"Licensed standard plus project metocean and operating design criteria","status":"PENDING_LICENSED_CLAUSE_REVIEW"},
]


def local_buckling_descriptors(profile, elastic_modulus_mpa=200000.0, poisson_ratio=0.3):
    """Return geometric slenderness and ideal elastic shell reference; no design resistance."""
    shape=str(profile.get("section_shape","")).upper()
    t=_positive(profile.get("wall_thickness_m"),"wall_thickness_m")
    E=_positive(elastic_modulus_mpa,"elastic_modulus_mpa")*1e6
    nu=float(poisson_ratio)
    if not math.isfinite(nu) or not -1.0<nu<0.5:
        raise ValueError("poisson_ratio must be finite and between -1 and 0.5.")
    result={"section_shape":shape,"wall_thickness_m":t,
      "classification":"GEOMETRIC_SLENDERNESS_AND_IDEAL_ELASTIC_REFERENCE_ONLY",
      "code_section_classification":"NOT_IMPLEMENTED","engineering_status":"REVIEW REQUIRED"}
    if shape=="PIPE":
        d=_positive(profile.get("outer_diameter_m"),"outer_diameter_m")
        if 2*t>=d: raise ValueError("PIPE requires OD > 2t.")
        radius=(d-t)/2.0
        ratio=d/t
        sigma_cr=E/(math.sqrt(3*(1-nu**2)))*(t/radius)
        result.update({"outer_diameter_m":d,"mean_radius_m":radius,
          "D_over_t":ratio,"mean_radius_over_t":radius/t,
          "ideal_long_cylinder_axial_elastic_buckling_stress_Pa":sigma_cr,
          "ideal_reference_warning":"Perfect, long, unstiffened cylindrical shell elastic bifurcation reference only; imperfection-sensitive and NOT a design capacity."})
    elif shape in ("BOX","RHS","SHS"):
        b=_positive(profile.get("section_width_m"),"section_width_m")
        h=_positive(profile.get("section_depth_m"),"section_depth_m")
        if b<=2*t or h<=2*t: raise ValueError("BOX/RHS/SHS outer dimensions must both exceed 2t.")
        result.update({"flat_width_over_t":(b-2*t)/t,
          "flat_depth_over_t":(h-2*t)/t,
          "code_plate_element_classification":"NOT_IMPLEMENTED",
          "note":"Flat plate width/thickness descriptors only; boundary restraint and residual stress not represented."})
    else:
        raise ValueError(f"Unsupported section shape {shape!r}.")
    result["limitations"]=["No API/AISC limiting slenderness or section-classification thresholds.",
      "No fabrication imperfections, ovality, residual stresses, weld effects, corrosion or stiffener effects.",
      "No hydrostatic collapse capacity, post-buckling strength or design resistance factors."]
    return result


def tubular_joint_action_distribution(model, assembly, response, joint_id, chord_member_ids=None):
    """Recover joint actions in local and global axes and describe tubular geometry.

    This is a mechanics-level action/geometry assessment, not an API RP 2A
    resistance check. Chord designations are user supplied and must be reviewed.
    """
    joints={str(j["joint_id"]):j for j in model.get("joints",[])}
    if str(joint_id) not in joints:
        raise ValueError(f"Unknown joint_id {joint_id!r}.")
    xyz={jid:tuple(float(j[k+"_m"]) for k in ("x","y","z")) for jid,j in joints.items()}
    elements={str(e["member_id"]):e for e in (assembly or {}).get("element_data",[])}
    profiles={str(p.get("profile_id")):p for p in model.get("profile_catalog",[])}
    chord_ids=set(str(x) for x in (chord_member_ids or []))
    connected=[]
    for m in model.get("members",[]):
        start=str(m["start_joint"]); end=str(m["end_joint"])
        if str(joint_id) not in (start,end): continue
        other=end if start==str(joint_id) else start
        vector=tuple(xyz[other][i]-xyz[str(joint_id)][i] for i in range(3))
        norm=math.sqrt(sum(v*v for v in vector))
        if norm<=0: raise ValueError(f"{m['member_id']}: zero-length joint direction.")
        unit=tuple(v/norm for v in vector)
        row=next((r for r in response.get("member_responses",[]) if str(r["member_id"])==str(m["member_id"])),None)
        if row is None: raise ValueError(f"Missing member response for {m['member_id']}.")
        end_index=0 if start==str(joint_id) else 1
        all_actions=[float(v) for v in row["end_actions_local_N_Nm"]]
        if len(all_actions)!=12 or not all(math.isfinite(v) for v in all_actions):
            raise ValueError(f"{m['member_id']}: expected 12 finite local end-action values.")
        actions=all_actions[end_index*6:(end_index+1)*6]
        entry={"member_id":str(m["member_id"]),"other_joint_id":other,
          "is_chord":str(m["member_id"]) in chord_ids,
          "joint_to_other_unit_vector_global":unit,
          "local_end_actions_N_Nm":{"N":actions[0],"Vy":actions[1],"Vz":actions[2],
             "T":actions[3],"My":actions[4],"Mz":actions[5]},
          "action_source":"FEM_LOCAL_END_ACTIONS"}
        element=elements.get(str(m["member_id"]))
        if element is not None:
            R=element.get("rotation_local_from_global")
            if R is None or len(R)!=3 or any(len(r)!=3 for r in R):
                raise ValueError(f"{m['member_id']}: invalid local/global rotation matrix.")
            # R maps global components to local components; transpose maps local to global.
            global_force=[sum(float(R[j][i])*actions[j] for j in range(3)) for i in range(3)]
            global_moment=[sum(float(R[j][i])*actions[j+3] for j in range(3)) for i in range(3)]
            axial=sum(global_force[i]*unit[i] for i in range(3))
            transverse=[global_force[i]-axial*unit[i] for i in range(3)]
            entry.update({
              "global_end_force_N":global_force,"global_end_moment_Nm":global_moment,
              "axial_action_along_joint_ray_N":axial,
              "transverse_action_magnitude_N":math.sqrt(sum(v*v for v in transverse)),
              "global_action_status":"TRANSFORMED_USING_ELEMENT_ROTATION"})
        else:
            entry["global_action_status"]="NOT_AVAILABLE_ASSEMBLY_ELEMENT_MISSING"
        profile=profiles.get(str(m.get("profile_id")),m)
        entry["section_profile_id"]=m.get("profile_id")
        entry["section_shape"]=str(profile.get("section_shape","")).upper()
        connected.append(entry)
    chords=[x for x in connected if x["is_chord"]]
    braces=[x for x in connected if not x["is_chord"]]
    count=len(braces)
    candidate=("NO_BRACE_OR_UNASSIGNED" if count==0 else
      "SINGLE_BRACE_TO_CHORD_CANDIDATE" if count==1 else
      "TWO_BRACE_TO_CHORD_CANDIDATE" if count==2 else "MULTI_BRACE_TO_CHORD_CANDIDATE")
    angles=[]
    geometry_pairs=[]
    for chord in chords:
      cp=profiles.get(str(next((m.get("profile_id") for m in model.get("members",[]) if str(m["member_id"])==chord["member_id"]), "")),{})
      for brace in braces:
        bp=profiles.get(str(next((m.get("profile_id") for m in model.get("members",[]) if str(m["member_id"])==brace["member_id"]), "")),{})
        dot=sum(chord["joint_to_other_unit_vector_global"][k]*brace["joint_to_other_unit_vector_global"][k] for k in range(3))
        angle=math.degrees(math.acos(max(-1.0,min(1.0,abs(dot)))))
        angles.append({"chord_member_id":chord["member_id"],"brace_member_id":brace["member_id"],
                       "acute_axis_angle_deg":angle})
        descriptor={"chord_member_id":chord["member_id"],"brace_member_id":brace["member_id"],
          "acute_axis_angle_deg":angle,"gap_m":"NOT_CAPTURED"}
        if str(cp.get("section_shape","")).upper()=="PIPE" and str(bp.get("section_shape","")).upper()=="PIPE":
            dc=_positive(cp.get("outer_diameter_m"),"chord OD")
            tc=_positive(cp.get("wall_thickness_m"),"chord thickness")
            db=_positive(bp.get("outer_diameter_m"),"brace OD")
            tb=_positive(bp.get("wall_thickness_m"),"brace thickness")
            descriptor.update({"beta_brace_to_chord_D_ratio":db/dc,
              "gamma_chord_D_over_2t":dc/(2*tc),"tau_brace_to_chord_t_ratio":tb/tc})
        else:
            descriptor["geometry_ratios"]="UNAVAILABLE_NON_PIPE_OR_MISSING_PROFILE"
        geometry_pairs.append(descriptor)
    mechanisms=[
      {"id":"CHORD_FACE_PLASTIFICATION","description":"Chord face yielding/plastification under brace load","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"CHORD_PUNCHING_SHEAR","description":"Punching shear around brace-to-chord intersection","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"CHORD_SIDEWALL_FAILURE","description":"Chord side-wall failure or crippling","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"CHORD_SHEAR","description":"Chord shear associated with joint action transfer","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"BRACE_FAILURE","description":"Brace member yielding, local buckling or fracture near joint","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"WELD_FAILURE","description":"Weld throat/length resistance and fracture","status":"MECHANISM_REGISTER_ONLY"},
      {"id":"CHORD_LOCAL_BUCKLING","description":"Chord wall/local instability under combined chord stress","status":"MECHANISM_REGISTER_ONLY"},
    ]
    return {"joint_id":str(joint_id),"candidate_topology":candidate,
      "connected_member_count":len(connected),"chord_member_count":len(chords),
      "brace_member_count":count,"brace_pair_angles":angles,
      "chord_brace_geometry_pairs":geometry_pairs,
      "connected_member_actions":connected,"potential_failure_mechanisms":mechanisms,
      "api_rp_2a_strength_check":"BLOCKED_NOT_IMPLEMENTED",
      "resistance_factor_status":"PENDING_LICENSED_CLAUSE_VERIFICATION",
      "classification_warning":"Topology and geometry descriptors only; not API RP 2A joint classification or resistance. Chord/brace designation and all geometry must be confirmed by the engineer.",
      "engineering_status":"REVIEW REQUIRED"}




def hydrostatic_external_pressure_pa(
    elevation_m: float,
    still_water_level_m: float,
    water_density_kg_m3: float = 1025.0,
    gravity_m_s2: float = 9.80665,
    water_depth_m: float | None = None,
) -> float:
    """Return gauge hydrostatic pressure within a still-water column.

    Pressure is zero at/above the supplied still-water level. When water depth
    is supplied, submergence is capped at that depth so a structural point below
    the seabed is not assigned additional water head. This is an external-
    pressure input estimate only; it does not model seabed surcharge, internal
    fluid, dynamics, trapped air, marine growth, or collapse resistance.
    """
    z = float(elevation_m)
    swl = float(still_water_level_m)
    rho = _positive(water_density_kg_m3, "water_density_kg_m3")
    gravity = _positive(gravity_m_s2, "gravity_m_s2")
    if not math.isfinite(z) or not math.isfinite(swl):
        raise ValueError("Elevation and still-water level must be finite.")
    submergence = max(0.0, swl - z)
    if water_depth_m is not None:
        depth = _positive(water_depth_m, "water_depth_m")
        submergence = min(submergence, depth)
    return rho * gravity * submergence


def pipe_circumferential_stress_distribution(
    profile, axial_force_N=0.0, My_Nm=0.0, Mz_Nm=0.0,
    internal_pressure_pa=0.0, external_pressure_pa=0.0, station_count=72,
    Vy_N=0.0, Vz_N=0.0, T_Nm=0.0,
):
    """Signed elastic longitudinal/hoop normal stress around a PIPE section.

    Coordinates use y = c*cos(theta), z = c*sin(theta). The adopted
    beam convention is sigma_x = N/A + My*z/Iy + Mz*y/Iz.
    Positive moments are signed inputs. This is a section-point stress
    distribution, not a tubular capacity or code check.
    """
    if str(profile.get("section_shape", "")).upper() != "PIPE":
        raise ValueError("Circumferential stress distribution requires a PIPE profile.")
    d = _positive(profile.get("outer_diameter_m"), "outer_diameter_m")
    t = _positive(profile.get("wall_thickness_m"), "wall_thickness_m")
    if 2.0 * t >= d:
        raise ValueError("PIPE requires outer diameter greater than twice wall thickness.")
    count = int(station_count)
    if count != station_count or count < 8:
        raise ValueError("station_count must be an integer of at least 8.")
    values = {
        "axial_force_N": float(axial_force_N),
        "My_Nm": float(My_Nm),
        "Mz_Nm": float(Mz_Nm),
        "Vy_N": float(Vy_N),
        "Vz_N": float(Vz_N),
        "T_Nm": float(T_Nm),
    }
    if not all(math.isfinite(v) for v in values.values()):
        raise ValueError("Axial force and signed bending moments must be finite.")
    p_int = _nonnegative(internal_pressure_pa, "internal_pressure_pa")
    p_ext = _nonnegative(external_pressure_pa, "external_pressure_pa")
    props = section_properties(profile)
    area = props["area_m2"]
    iy = props["Iy_m4"]
    iz = props["Iz_m4"]
    c = d / 2.0
    mean_diameter = d - t
    mean_radius = mean_diameter / 2.0
    enclosed_mean_area = math.pi * mean_radius**2
    net_pressure = p_int - p_ext
    torsional_shear = values["T_Nm"] / (2.0 * enclosed_mean_area * t)
    pressure_longitudinal = net_pressure * mean_diameter / (4.0 * t)
    hoop = net_pressure * mean_diameter / (2.0 * t)
    rows = []
    for index in range(count):
        theta = 2.0 * math.pi * index / count
        y = c * math.cos(theta)
        z = c * math.sin(theta)
        sigma_axial = values["axial_force_N"] / area
        sigma_my = values["My_Nm"] * z / iy
        sigma_mz = values["Mz_Nm"] * y / iz
        sigma_longitudinal = sigma_axial + sigma_my + sigma_mz + pressure_longitudinal
        # Plane-stress equivalent from the two normal components only. Shear
        # components are deliberately excluded and must not be mistaken for
        # a complete von Mises stress field.
        # Thin-wall closed circular-section shear flow. The transverse
        # component integrates to Vy/Vz; Bredt shear is uniform and integrates
        # to the applied torque. This is an ideal membrane approximation.
        tau_transverse = (
            values["Vz_N"] * math.cos(theta) - values["Vy_N"] * math.sin(theta)
        ) / (math.pi * mean_radius * t)
        tau_total = tau_transverse + torsional_shear
        vm_normal_only = math.sqrt(
            sigma_longitudinal**2 + hoop**2 - sigma_longitudinal * hoop
        )
        vm_with_pipe_shear = math.sqrt(
            max(0.0, sigma_longitudinal**2 + hoop**2
                - sigma_longitudinal * hoop + 3.0 * tau_total**2)
        )
        rows.append({
            "station_index": index,
            "theta_rad": theta,
            "y_m": y,
            "z_m": z,
            "sigma_axial_Pa": sigma_axial,
            "sigma_bending_My_Pa": sigma_my,
            "sigma_bending_Mz_Pa": sigma_mz,
            "sigma_longitudinal_Pa": sigma_longitudinal,
            "sigma_hoop_Pa": hoop,
            "tau_transverse_Pa": tau_transverse,
            "tau_torsion_Pa": torsional_shear,
            "tau_total_Pa": tau_total,
            "von_mises_normal_stress_only_Pa": vm_normal_only,
            "von_mises_with_pipe_shear_Pa": vm_with_pipe_shear,
        })
    longitudinal_values = [row["sigma_longitudinal_Pa"] for row in rows]
    vm_values = [row["von_mises_normal_stress_only_Pa"] for row in rows]
    vm_shear_values = [row["von_mises_with_pipe_shear_Pa"] for row in rows]
    max_index = max(range(count), key=lambda i: longitudinal_values[i])
    min_index = min(range(count), key=lambda i: longitudinal_values[i])
    vm_max_index = max(range(count), key=lambda i: vm_values[i])
    vm_shear_max_index = max(range(count), key=lambda i: vm_shear_values[i])
    return {
        "classification": "SIGNED_PIPE_SECTION_NORMAL_STRESS_DISTRIBUTION_NOT_CODE_CHECK",
        "coordinate_convention": "y=c*cos(theta), z=c*sin(theta); sigma_x=N/A+My*z/Iy+Mz*y/Iz",
        "station_count": count,
        "stations": rows,
        "max_tensile_longitudinal_stress_Pa": longitudinal_values[max_index],
        "max_tensile_station_index": max_index,
        "max_compressive_longitudinal_stress_Pa": longitudinal_values[min_index],
        "max_compressive_station_index": min_index,
        "max_von_mises_normal_stress_only_Pa": vm_values[vm_max_index],
        "max_von_mises_normal_stress_only_station_index": vm_max_index,
        "max_von_mises_with_pipe_shear_Pa": vm_shear_values[vm_shear_max_index],
        "max_von_mises_with_pipe_shear_station_index": vm_shear_max_index,
        "max_abs_transverse_shear_Pa": max(abs(row["tau_transverse_Pa"]) for row in rows),
        "torsional_shear_Pa": torsional_shear,
        "hoop_normal_stress_Pa": hoop,
        "net_internal_pressure_Pa": net_pressure,
        "engineering_status": "REVIEW REQUIRED",
        "limitations": [
            "Elastic beam-section normal stress only; no local shell, weld or joint stress concentration.",
            "Thin-wall closed-end pressure membrane approximation; no thick-cylinder or external-pressure collapse solution.",
            "Pipe shear uses ideal thin-wall closed-circle shear flow for transverse force and Bredt torsion; local shear concentrations, warping, joints and thick-wall effects are excluded.",
            "The shear-inclusive von Mises estimate is an ideal membrane-section estimate, not a shell/solid FE stress field or code check.",
            "No API RP 2A resistance equation, resistance factor or acceptance criterion is applied.",
        ],
    }


def combined_load_interaction_screen(profile, material, actions, poisson_ratio=0.3):
    """Elastic plane-stress interaction for tubular pressure plus beam actions; non-code."""
    props=section_properties(profile)
    shape=str(profile.get("section_shape","")).upper()
    E=_positive(material.get("elastic_modulus_mpa",profile.get("elastic_modulus_mpa",200000.0)),"elastic_modulus_mpa")
    fy=_positive(material.get("fy_mpa",profile.get("fy_mpa")),"fy_mpa")
    nu=float(poisson_ratio)
    if not math.isfinite(nu) or not -1.0<nu<0.5: raise ValueError("Invalid Poisson ratio.")
    A=props["area_m2"]; Iy=props["Iy_m4"]; Iz=props["Iz_m4"]
    def nz(name): return _nonnegative(actions.get(name,0.0),name)
    N=nz("axial_tension_N")-nz("axial_compression_N")
    My=nz("My_Nm"); Mz=nz("Mz_Nm"); V=nz("shear_N"); T=nz("torque_Nm")
    shear_area=_positive(actions.get("transverse_shear_area_m2",A),"transverse_shear_area_m2")
    if shape=="PIPE":
        d=float(profile["outer_diameter_m"]); t=float(profile["wall_thickness_m"])
        if 2*t>=d: raise ValueError("PIPE requires OD > 2t.")
        c=d/2; Sy=Iy/c; Sz=Iz/c
        tau_t=T*c/props["J_m4"]
        dm=d-t
        p_int=nz("internal_pressure_pa"); p_ext=nz("external_pressure_pa")
        pnet=p_int-p_ext
        hoop=pnet*dm/(2*t)
        pressure_long=pnet*dm/(4*t)
        pressure_scope="THIN_WALL_CLOSED_END_MEMBRANE_APPROXIMATION"
    elif shape in ("BOX","RHS","SHS"):
        b=float(profile["section_width_m"]); h=float(profile["section_depth_m"]); t=float(profile["wall_thickness_m"])
        Sy=Iy/(h/2); Sz=Iz/(b/2)
        am=(b-t)*(h-t)
        tau_t=T/(2*am*t)
        if nz("internal_pressure_pa") or nz("external_pressure_pa"):
            raise ValueError("Internal/external pressure interaction is currently supported only for PIPE.")
        hoop=0.0; pressure_long=0.0; pressure_scope="NOT_APPLICABLE"
    else:
        raise ValueError(f"Unsupported section shape {shape!r}.")
    sigma_axial=N/A
    # My and Mz are supplied as non-negative magnitudes. Their absolute
    # extreme-fibre contributions are added to form an envelope indicator;
    # this is not a signed pointwise circumferential stress distribution.
    sigma_bending_y=My/Sy
    sigma_bending_z=Mz/Sz
    sigma_bending=sigma_bending_y+sigma_bending_z
    sigma_long=sigma_axial+sigma_bending+pressure_long
    tau_transverse=V/shear_area
    tau_combined=math.hypot(tau_t,tau_transverse)
    # Plane-stress von Mises for longitudinal and circumferential membrane stresses.
    vm=math.sqrt(max(0.0,sigma_long**2+hoop**2-sigma_long*hoop+3*tau_combined**2))
    fy_pa=fy*1e6
    return {"classification":"ELASTIC_COMBINED_ACTION_SCREEN_NOT_CODE_CHECK",
      "longitudinal_normal_stress_Pa":sigma_long,"hoop_normal_stress_Pa":hoop,
      "axial_normal_stress_component_Pa":sigma_axial,
      "bending_normal_stress_about_y_envelope_Pa":sigma_bending_y,
      "bending_normal_stress_about_z_envelope_Pa":sigma_bending_z,
      "bending_normal_stress_envelope_sum_Pa":sigma_bending,
      "bending_superposition_basis":"SUM_OF_ABSOLUTE_EXTREME_FIBRE_CONTRIBUTIONS_NOT_SIGNED_POINTWISE_STRESS",
      "torsional_shear_stress_Pa":tau_t,"average_transverse_shear_stress_Pa":tau_transverse,
      "combined_shear_stress_Pa":tau_combined,"von_mises_estimate_Pa":vm,
      "von_mises_to_fy_ratio":vm/fy_pa,
      "pressure_model":pressure_scope,"net_internal_pressure_Pa":(nz("internal_pressure_pa")-nz("external_pressure_pa")) if shape=="PIPE" else None,
      "engineering_status":"REVIEW REQUIRED",
      "limitations":["Elastic stress superposition only; no resistance factors or code interaction equation.",
        "Bending My and Mz contributions are added by absolute magnitude as an envelope indicator; signed pointwise stress around the section is not calculated.",
        "Beam stress assumes gross section and ideal elastic section moduli; no local stress concentration.",
        "Thin-wall pressure membrane approximation for PIPE only; no external-pressure collapse or thick-wall solution.",
        "Transverse shear uses explicitly entered area or gross-area average; no section shear distribution.",
        "Torsion uses closed thin-wall section approximation for BOX/RHS/SHS.",
        "No local buckling, fatigue, fracture, plasticity, P-Delta or tubular joint resistance."]}
