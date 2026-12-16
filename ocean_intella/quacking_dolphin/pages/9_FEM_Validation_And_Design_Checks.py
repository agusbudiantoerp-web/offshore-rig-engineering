"""Stage 6 · FEM validation, equilibrium, convergence and member screening."""
import json
import numpy as np
import pandas as pd
import streamlit as st

from engineering_validation.geometry.fem_validation import (
    cantilever_uniform_load_benchmark, portal_frame_independent_benchmark,
    space_frame_3d_independent_benchmark, audit_global_equilibrium,
    convergence_audit, run_automatic_refinement_study, dispatch_member_capacity,
)
from engineering_validation.standards_registry import get_default_design_basis, SUPPORTING_STEEL_DESIGN_BASIS
from engineering_validation.geometry.structural_mechanics_screening import (
    mechanics_member_screen, tubular_member_diagnostics,
    tubular_joint_geometry_diagnostics, API_RP_2A_CLAUSE_TRACEABILITY,
    local_buckling_descriptors, tubular_joint_action_distribution,
    combined_load_interaction_screen,
)

st.set_page_config(page_title="FEM Validation & Design Checks", page_icon="🧪", layout="wide")
st.title("FEM Validation, Member Design Checks & Audit")
st.caption("Stage 6 · Verification tools and preliminary screening · SI units")
st.warning("REVIEW REQUIRED — this page does not issue design approval. API RP 2A numerical resistance checks are not implemented. The existing AISC screen is a legacy preliminary screen and is not verified against AISC 360-22.")
selected_basis = get_default_design_basis()
st.header("Project design basis")
st.write("**Selected offshore basis:** API RP 2A-LRFD · 2nd Edition (August 2019), reaffirmed July 2024")
st.write("**Supporting steel reference:** ANSI/AISC 360-22 (2022) · LRFD")
doc_control = selected_basis.get("document_control", {})
st.caption("Bibliographic identity is verified from public publisher/catalogue metadata. Licensed full text, amendments/errata and clause-by-clause review are still required before numerical implementation.")
with st.expander("API RP 2A-LRFD document control", expanded=True):
    st.json(doc_control)
st.json({
    "offshore_basis": selected_basis,
    "supporting_steel_reference": SUPPORTING_STEEL_DESIGN_BASIS,
    "api_numerical_checks": "BLOCKED_NOT_IMPLEMENTED",
    "engineering_status": "REVIEW REQUIRED",
})
model = st.session_state.get("main_structure_model")
if not isinstance(model, dict):
    st.info("Publish the canonical model from Main Structure Model Builder before running project-specific audits.")
else:
    st.write(f"Canonical model schema: **{model.get('schema_version','unknown')}** · Joints: **{len(model.get('joints',[]))}** · Members: **{len(model.get('members',[]))}**")

st.header("1 · Analytical solver benchmark")
if st.button("Run cantilever analytical benchmark", type="primary"):
    try:
        st.session_state["s6_cantilever"] = cantilever_uniform_load_benchmark()
    except Exception as exc:
        st.error(f"Benchmark failed: {exc}")
bench = st.session_state.get("s6_cantilever")
if bench:
    st.json(bench)
    st.metric("Cantilever benchmark", "PASS" if bench["passed"] else "FAIL")
x, y = st.columns(2)
if x.button("Run independent portal-frame benchmark"):
    try:
        st.session_state["s6_portal"] = portal_frame_independent_benchmark()
    except Exception as exc:
        st.error(f"Portal benchmark failed: {exc}")
if y.button("Run independent 3D space-frame benchmark"):
    try:
        st.session_state["s6_space3d"] = space_frame_3d_independent_benchmark()
    except Exception as exc:
        st.error(f"3D benchmark failed: {exc}")
for key, label in (("s6_portal", "Portal-frame benchmark"), ("s6_space3d", "3D space-frame benchmark")):
    value = st.session_state.get(key)
    if value:
        st.write(label)
        st.json(value)
        st.metric(label, "PASS" if value["passed"] else "FAIL",
                  f"max relative error {value['max_relative_error']:.3e}")

st.header("2 · Global force and moment equilibrium")
solved = st.session_state.get("s5_solved", [])
assembly = st.session_state.get("s5_assembly")
cases = st.session_state.get("s5_cases", [])
if model and assembly and solved and len(solved) == len(cases):
    case_map = {str(c.get("case_id")): c for c in cases}
    rows = []
    for item in solved:
        result, load = item["result"], item["load"]
        audit = audit_global_equilibrium(model, assembly, load, result)
        rows.append({"Load case": result["case_id"],
                     "Force residual": audit["normalized_force_residual"],
                     "Moment residual": audit["normalized_moment_residual"],
                     "Tolerance": audit["tolerance"],
                     "Audit": "PASS" if audit["passed"] else "FAIL"})
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
else:
    st.info("Solve the load cases first in FEM Load Cases & Structural Response. This page will audit those exact solved cases.")

st.header("3 · Automatic mesh and station-recovery refinement")
st.caption("The engine subdivides every member, rebuilds the global stiffness matrix, and re-solves every saved load case at each mesh level. Station recovery is then repeated at increasing station counts on the finest mesh.")
if isinstance(model, dict):
    saved_cases = st.session_state.get("s5_cases", [])
    restraint_df = st.session_state.get("s5_restraints")
    if saved_cases and restraint_df is not None:
        restraint_rows = restraint_df.to_dict("records") if hasattr(restraint_df, "to_dict") else []
        restraints = {str(row["joint_id"]): [bool(row[k]) for k in ("UX","UY","UZ","RX","RY","RZ")] for row in restraint_rows}
        a, b, d = st.columns(3)
        mesh_levels = a.multiselect("Subdivisions per original member", [1,2,4,8], default=[1,2,4])
        station_levels = b.multiselect("Recovery stations per member", [11,21,41,81,161], default=[21,41,81])
        conv_tol = d.number_input("Maximum relative change", min_value=0.0001, max_value=0.5, value=0.02, format="%.4f")
        if st.button("Run automatic mesh + station study", type="primary", disabled=len(mesh_levels)<2 or len(station_levels)<2):
            try:
                result = run_automatic_refinement_study(model, saved_cases, restraints,
                    subdivision_levels=tuple(sorted(mesh_levels)), station_levels=tuple(sorted(station_levels)),
                    tolerance=conv_tol)
                st.session_state["s6_auto_refinement"] = result
            except Exception as exc:
                st.error(f"Automatic refinement failed: {exc}")
    else:
        st.info("Save and solve at least one load case on the FEM Load Cases page, including support restraints, before running automatic refinement.")
auto_ref = st.session_state.get("s6_auto_refinement")
if auto_ref:
    st.subheader("Mesh refinement results")
    mesh_rows = [{"Mesh": x["level"], "Elements": x["element_count"],
                  "Maximum displacement (m)": x["max_displacement_m"],
                  "Maximum von Mises estimate (Pa)": x["max_stress_pa"]}
                 for x in auto_ref["mesh_levels"]]
    st.dataframe(pd.DataFrame(mesh_rows), use_container_width=True, hide_index=True)
    st.write("Mesh convergence")
    st.json(auto_ref["mesh_convergence"])
    st.write("Station recovery convergence")
    st.json(auto_ref["station_convergence"])
    st.warning("A convergence PASS is numerical evidence only. It does not establish model adequacy, code compliance, or design approval.")

st.header("4–5 · Member capacity, unity ratio, buckling and axial–bending interaction")
if model and assembly:
    standard = st.selectbox("Member screening basis", ["API RP 2A-LRFD", "AISC 360 (legacy preliminary screen only)", "API RP 2A-WSD"])
    if standard == "AISC 360 (legacy preliminary screen only)":
        standard = "AISC 360"
    st.caption("API RP 2A-LRFD = 2nd Edition (2019). API RP 2A-WSD = 22nd Edition (2014), reaffirmed June 2025. AISC 360 reference = 2022; the current AISC screening equations are not validated to that edition.")
    members = model.get("members", [])
    profiles = {str(p.get("profile_id")): p for p in model.get("profile_catalog", [])}
    member_ids = [str(m.get("member_id")) for m in members]
    if member_ids:
        selected_id = st.selectbox("Member", member_ids)
        member = next(m for m in members if str(m.get("member_id")) == selected_id)
        profile = profiles.get(str(member.get("profile_id")), member)
        element = next((e for e in assembly.get("element_data", []) if e["member_id"] == selected_id), None)
        if element:
            st.caption(f"Length: {element['length_m']:.3f} m · Section profile: {member.get('profile_id','member dimensions')}")
            kl = st.number_input("Effective length factor K (engineering input)", min_value=0.1, value=1.0, step=0.1)
            pr = st.number_input("Peak axial compression Pr (N)", min_value=0.0, value=0.0)
            mry = st.number_input("Peak moment about local y (Nm)", min_value=0.0, value=0.0)
            mrz = st.number_input("Peak moment about local z (Nm)", min_value=0.0, value=0.0)
            if st.button("Run member screening"):
                try:
                    member_for_check = dict(member)
                    member_for_check["length_m"] = element["length_m"]
                    result = dispatch_member_capacity(standard, member_for_check, profile,
                        {"Pr_N":pr,"Mry_Nm":mry,"Mrz_Nm":mrz},
                        effective_length_factor=kl)
                    st.session_state["s6_member_check"] = result
                except Exception as exc:
                    st.error(str(exc))
            if st.session_state.get("s6_member_check"):
                result = st.session_state["s6_member_check"]
                st.json(result)
                if result.get("status") == "BLOCKED_NOT_IMPLEMENTED":
                    st.error("Numerical capacity check is blocked for this standard.")
                elif "unity_ratio" in result:
                    st.metric("Preliminary unity ratio", f"{result['unity_ratio']:.3f}",
                              "SCREEN PASS" if result["screening_pass"] else "SCREEN FAIL")
                    st.warning("AISC screening omits multiple mandatory limit states. Do not use this ratio as a final code compliance result.")
else:
    st.info("A canonical FEM model and assembled analysis are required for member screening.")

st.header("6 · General mechanics screening and offshore tubular diagnostics")
st.caption("Independent mechanics estimates only. These are not API RP 2A-LRFD or AISC code checks; no code resistance factors are applied.")
if isinstance(model, dict):
    profile_map = {str(p.get("profile_id")): p for p in model.get("profile_catalog", [])}
    available_members = [m for m in model.get("members", []) if str(m.get("profile_id")) in profile_map]
    if available_members:
        mech_member_id = st.selectbox("Mechanics screening member", [str(m.get("member_id")) for m in available_members], key="s6_mech_member")
        mech_member = next(m for m in available_members if str(m.get("member_id")) == mech_member_id)
        mech_profile = profile_map[str(mech_member.get("profile_id"))]
        mc1, mc2, mc3 = st.columns(3)
        mech_tension = mc1.number_input("Tension (N)", min_value=0.0, value=0.0, key="s6_mech_tension")
        mech_compression = mc1.number_input("Compression (N)", min_value=0.0, value=0.0, key="s6_mech_compression")
        mech_shear = mc2.number_input("Shear (N)", min_value=0.0, value=0.0, key="s6_mech_shear")
        mech_torque = mc2.number_input("Torque (Nm)", min_value=0.0, value=0.0, key="s6_mech_torque")
        mech_my = mc3.number_input("Moment My (Nm)", min_value=0.0, value=0.0, key="s6_mech_my")
        mech_mz = mc3.number_input("Moment Mz (Nm)", min_value=0.0, value=0.0, key="s6_mech_mz")
        mech_k = st.number_input("Effective length factor K (user input)", min_value=0.1, value=1.0, key="s6_mech_k")
        if st.button("Run general mechanics screening"):
            try:
                selected_element = next((e for e in (assembly or {}).get("element_data", []) if e.get("member_id") == mech_member_id), None)
                member_input = dict(mech_member)
                if selected_element:
                    member_input["length_m"] = selected_element["length_m"]
                result = mechanics_member_screen(member_input, mech_profile, {
                    "tension_N":mech_tension,"compression_N":mech_compression,
                    "shear_N":mech_shear,"torque_Nm":mech_torque,"My_Nm":mech_my,"Mz_Nm":mech_mz
                }, effective_length_factor=mech_k)
                st.session_state["s6_general_mechanics"] = result
            except Exception as exc:
                st.error(f"Mechanics screening failed: {exc}")
        if st.session_state.get("s6_general_mechanics"):
            st.json(st.session_state["s6_general_mechanics"])
            st.warning("The reported screening interaction is not a code equation and must not be used for design acceptance.")
        if st.button("Run local-buckling geometry diagnostics"):
            try:
                mech_mat = mech_member.get("material_properties") or mech_profile
                st.session_state["s6_local_buckling"] = local_buckling_descriptors(
                    mech_profile, mech_mat.get("elastic_modulus_mpa", 200000.0))
            except Exception as exc:
                st.error(f"Local-buckling diagnostics failed: {exc}")
        if st.session_state.get("s6_local_buckling"):
            st.json(st.session_state["s6_local_buckling"])
        st.subheader("Combined axial, bending, shear, torsion and pressure interaction")
        ci1, ci2, ci3 = st.columns(3)
        ci_t = ci1.number_input("Interaction tension (N)", min_value=0.0, value=0.0, key="s6_ci_t")
        ci_c = ci1.number_input("Interaction compression (N)", min_value=0.0, value=0.0, key="s6_ci_c")
        ci_v = ci2.number_input("Interaction shear (N)", min_value=0.0, value=0.0, key="s6_ci_v")
        ci_torque = ci2.number_input("Interaction torque (Nm)", min_value=0.0, value=0.0, key="s6_ci_torque")
        ci_my = ci3.number_input("Interaction My (Nm)", min_value=0.0, value=0.0, key="s6_ci_my")
        ci_mz = ci3.number_input("Interaction Mz (Nm)", min_value=0.0, value=0.0, key="s6_ci_mz")
        ci_area = st.number_input("Transverse shear area (m²; default gross area)", min_value=0.0, value=0.0, key="s6_ci_area")
        ci_pint = ci1.number_input("Internal pressure (Pa)", min_value=0.0, value=0.0, key="s6_ci_pint")
        ci_pext = ci2.number_input("External pressure (Pa)", min_value=0.0, value=0.0, key="s6_ci_pext")
        if st.button("Run combined elastic stress interaction"):
            try:
                ci_actions = {"axial_tension_N":ci_t,"axial_compression_N":ci_c,
                    "shear_N":ci_v,"torque_Nm":ci_torque,"My_Nm":ci_my,"Mz_Nm":ci_mz,
                    "internal_pressure_pa":ci_pint,"external_pressure_pa":ci_pext}
                if ci_area > 0:
                    ci_actions["transverse_shear_area_m2"] = ci_area
                st.session_state["s6_combined_interaction"] = combined_load_interaction_screen(
                    mech_profile, mech_member.get("material_properties") or mech_profile, ci_actions)
            except Exception as exc:
                st.error(f"Combined interaction failed: {exc}")
        if st.session_state.get("s6_combined_interaction"):
            st.json(st.session_state["s6_combined_interaction"])
            st.warning("Von Mises is an elastic stress estimate, not a code unity check or design acceptance criterion.")
        if str(mech_profile.get("section_shape", "")).upper() == "PIPE":
            st.subheader("Tubular member diagnostics")
            pc1, pc2 = st.columns(2)
            pint = pc1.number_input("Internal pressure (Pa)", min_value=0.0, value=0.0, key="s6_pipe_pint")
            pext = pc2.number_input("External pressure (Pa)", min_value=0.0, value=0.0, key="s6_pipe_pext")
            if st.button("Calculate tubular geometry and membrane diagnostics"):
                st.session_state["s6_tubular_diagnostics"] = tubular_member_diagnostics(mech_profile, pint, pext)
            if st.session_state.get("s6_tubular_diagnostics"):
                st.json(st.session_state["s6_tubular_diagnostics"])
    else:
        st.info("No canonical member has a matching profile-catalog entry for mechanics screening.")
else:
    st.info("Publish the canonical structure model to enable mechanics screening.")

st.subheader("Tubular joint geometry descriptors")
st.caption("Geometry-only beta, gamma, tau, brace angle and gap descriptors. No joint strength or punching-shear equation is enabled.")
pipe_profiles = [p for p in (model or {}).get("profile_catalog", []) if str(p.get("section_shape", "")).upper() == "PIPE"] if isinstance(model, dict) else []
if len(pipe_profiles) >= 2:
    chord_id = st.selectbox("Chord profile", [str(p["profile_id"]) for p in pipe_profiles], key="s6_chord_profile")
    brace_id = st.selectbox("Brace profile", [str(p["profile_id"]) for p in pipe_profiles], index=1, key="s6_brace_profile")
    angle = st.number_input("Brace angle (degrees)", min_value=0.1, max_value=90.0, value=45.0, key="s6_brace_angle")
    gap = st.number_input("Brace gap (m)", min_value=0.0, value=0.1, key="s6_brace_gap")
    if st.button("Calculate tubular joint geometry descriptors"):
        try:
            st.session_state["s6_tubular_joint_geometry"] = tubular_joint_geometry_diagnostics(
                next(p for p in pipe_profiles if str(p["profile_id"]) == chord_id),
                next(p for p in pipe_profiles if str(p["profile_id"]) == brace_id), angle, gap)
        except Exception as exc:
            st.error(f"Tubular joint geometry failed: {exc}")
    if st.session_state.get("s6_tubular_joint_geometry"):
        st.json(st.session_state["s6_tubular_joint_geometry"])
else:
    st.info("At least two PIPE profiles are needed for tubular joint geometry descriptors.")

st.subheader("Tubular joint connected-member force distribution")
st.caption("Recovers FEM end actions in local and global axes, projects axial/transverse actions along each member ray, and reports chord/brace geometry ratios plus potential failure mechanisms. These are mechanics descriptors, not API joint resistance checks.")
solved_joint_cases = st.session_state.get("s5_solved", [])
if isinstance(model, dict) and solved_joint_cases:
    joint_ids = [str(j["joint_id"]) for j in model.get("joints", [])]
    selected_joint = st.selectbox("Joint for force distribution", joint_ids, key="s6_joint_action_id")
    case_ids = [str(x["result"].get("case_id")) for x in solved_joint_cases]
    selected_case_id = st.selectbox("Solved load case", case_ids, key="s6_joint_action_case")
    selected_solved = next(x for x in solved_joint_cases if str(x["result"].get("case_id")) == selected_case_id)
    member_ids_for_joint = [str(m["member_id"]) for m in model.get("members", [])]
    chord_ids = st.multiselect("Identify chord member(s)", member_ids_for_joint, key="s6_joint_chord_ids")
    if st.button("Recover joint member actions"):
        try:
            st.session_state["s6_joint_action_distribution"] = tubular_joint_action_distribution(
                model, assembly or {}, selected_solved["result"], selected_joint, chord_ids)
        except Exception as exc:
            st.error(f"Joint action recovery failed: {exc}")
    if st.session_state.get("s6_joint_action_distribution"):
        st.json(st.session_state["s6_joint_action_distribution"])
else:
    st.info("Solve at least one FEM load case before extracting tubular joint force distribution.")

st.subheader("API RP 2A-LRFD clause traceability register")
st.caption("Clause references intentionally remain blank until verified against the licensed 2019(R2024) publication and project amendments. No clause numbers are inferred.")
st.dataframe(pd.DataFrame(API_RP_2A_CLAUSE_TRACEABILITY), use_container_width=True, hide_index=True)

st.header("6 · Traceability and validation status")
audit_record = {
    "model_schema": model.get("schema_version") if isinstance(model, dict) else None,
    "solver_scope": "Linear elastic 3D Euler-Bernoulli frame",
    "benchmark_status": "CANTILEVER_ONLY" if bench else "NOT_RUN",
    "portal_frame_benchmark": "PASS" if st.session_state.get("s6_portal", {}).get("passed") else "NOT_RUN_OR_FAILED",
    "3d_frame_independent_benchmark": "PASS" if st.session_state.get("s6_space3d", {}).get("passed") else "NOT_RUN_OR_FAILED",
    "automatic_refinement": "COMPLETED" if auto_ref else "NOT_RUN",
    "selected_offshore_design_basis": selected_basis,
    "supporting_steel_reference": SUPPORTING_STEEL_DESIGN_BASIS,
    "api_rp2a_numerical_capacity": "NOT_IMPLEMENTED",
    "general_mechanics_screening": "AVAILABLE_NON_CODE_MECHANICS_ONLY",
    "tubular_member_diagnostics": "GEOMETRY_AND_THIN_WALL_STRESS_ONLY",
    "tubular_joint_strength": "NOT_IMPLEMENTED",
    "local_buckling": "GEOMETRIC_AND_IDEAL_ELASTIC_REFERENCE_ONLY",
    "combined_load_interaction": "ELASTIC_STRESS_ESTIMATE_NOT_CODE_EQUATION",
    "api_clause_traceability": API_RP_2A_CLAUSE_TRACEABILITY,
    "aisc_360_numerical_capacity": "LEGACY_PRELIMINARY_SCREEN_NOT_EDITION_VERIFIED",
    "engineering_status": "REVIEW REQUIRED",
}
st.json(audit_record)

st.subheader("Downloadable validation evidence")
evidence = {
    "audit_record": audit_record,
    "canonical_model_input": model if isinstance(model, dict) else None,
    "load_case_definitions": st.session_state.get("s5_cases", []),
    "solved_load_cases": st.session_state.get("s5_solved", []),
    "cantilever_analytical_benchmark": st.session_state.get("s6_cantilever"),
    "convergence_evaluation": st.session_state.get("s6_convergence_result"),
    "automatic_mesh_and_station_refinement": st.session_state.get("s6_auto_refinement"),
    "portal_frame_benchmark": st.session_state.get("s6_portal"),
    "space_frame_3d_benchmark": st.session_state.get("s6_space3d"),
    "member_capacity_screen": st.session_state.get("s6_member_check"),
    "general_mechanics_screening": st.session_state.get("s6_general_mechanics"),
    "tubular_member_diagnostics": st.session_state.get("s6_tubular_diagnostics"),
    "tubular_joint_geometry": st.session_state.get("s6_tubular_joint_geometry"),
    "local_buckling_diagnostics": st.session_state.get("s6_local_buckling"),
    "combined_load_interaction": st.session_state.get("s6_combined_interaction"),
    "tubular_joint_action_distribution": st.session_state.get("s6_joint_action_distribution"),
    "api_rp_2a_clause_traceability": API_RP_2A_CLAUSE_TRACEABILITY,
    "selected_offshore_design_basis": selected_basis,
    "supporting_steel_reference": SUPPORTING_STEEL_DESIGN_BASIS,
    "limitations": [
        "Benchmark references validate the defined idealized frame cases only; they do not validate arbitrary project geometry or loads.",
        "API RP 2A numerical member resistance checks are not implemented.",
        "General mechanics screening uses gross-section yield, elastic Euler buckling, elastic first-yield bending and average shear estimates; it is not a code check.",
        "Tubular pressure diagnostics use thin-wall membrane estimates only; external-pressure collapse and tubular-joint strength are not implemented.",
        "Local-buckling outputs are D/t or plate-width/t descriptors and an ideal elastic shell reference only; no API/AISC section classification or resistance is implemented.",
        "Tubular-joint action recovery reports FEM local end actions and candidate topology only; chord/brace designation and API joint classification require engineering review.",
        "Combined von Mises interaction is an elastic stress estimate only, not a code unity equation.",
        "API RP 2A clause references remain blank pending licensed clause verification; no clause numbers are fabricated.",
        "AISC output is a legacy preliminary screen and is not verified against ANSI/AISC 360-22.",
        "The selected API RP 2A-LRFD 2nd Edition (2019) basis is metadata only; numerical resistance checks remain blocked pending licensed clause verification.",
        "Linear elastic Euler-Bernoulli frame model; no P-Delta, geometric imperfections, fatigue, nonlinear buckling, or connection stiffness.",
    ],
    "engineering_status": "REVIEW REQUIRED",
}
st.download_button("Download complete validation evidence (JSON)",
    data=json.dumps(evidence, indent=2, default=str),
    file_name="fem_validation_audit_evidence.json",
    mime="application/json")

