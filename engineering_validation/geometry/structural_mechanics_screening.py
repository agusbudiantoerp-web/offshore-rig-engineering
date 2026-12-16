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
    sy=Iy/(math.sqrt(Iy/A)*0+_positive(profile.get("section_depth_m",profile.get("outer_diameter_m")),"section depth")/2) if False else None
    # Elastic section moduli from gross extreme-fibre dimensions.
    if str(profile.get("section_shape","")).upper()=="PIPE":
        c=float(profile["outer_diameter_m"])/2
        S_y=Iy/c; S_z=Iz/c
    else:
        S_y=Iy/(float(profile["section_depth_m"])/2)
        S_z=Iz/(float(profile["section_width_m"])/2)
    m_y=fy*S_y; m_z=fy*S_z
    v_yield=fy*A/math.sqrt(3.0)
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
      "von_mises_average_shear_yield_ratio":math.sqrt(3)*shear_avg/fy,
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
