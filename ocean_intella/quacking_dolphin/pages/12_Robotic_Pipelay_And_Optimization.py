"""Robotic S-lay / J-lay and pipelay optimization project workspace."""
from __future__ import annotations

import json
import streamlit as st

from engineering_validation.robotic_slay_adapter import (
    RoboticPipelayAdapterError,
    RoboticPipelayExecutionError,
    SLayProjectInputs,
    SLaySolverControls,
    catenary_profile_reference,
    run_v8a_original_notebook,
)
from engineering_validation.pipelay_ga_project_adapter import (
    PipelayGAConfig,
    PipelayGAConstraints,
    PipelayGAProjectInputs,
    run_project_pipelay_ga,
)
from engineering_validation.pipelay_report import (
    build_pipelay_ga_report_pdf,
    build_slay_dynamic_report_pdf,
)

st.set_page_config(page_title="Robotic Pipelay & Optimization", page_icon="🤖", layout="wide")
st.title("🤖 Robotic S-lay / J-lay & Pipelay Optimization")
st.caption("STAGE 1 · PROJECT INPUTS · PRESERVED SOLVERS · TRACEABLE CALCULATION RECORDS")

project_register = st.session_state.get("offshore_rig_project_register")
if project_register:
    project = project_register.get("project", {})
    project_id = (project.get("code") or project.get("name") or "").strip()
    st.success(
        f"Shared project: {project.get('name', 'Unnamed')} · "
        f"Revision {project.get('revision', '—')} · "
        f"{project.get('input_governance', {}).get('maturity', 'Maturity not recorded')}"
    )
else:
    project = {}
    project_id = ""
    st.warning("Create/save the shared project register first. Solver workflows on this page require a project identity.")
    st.page_link("pages/3_Project_Setup.py", label="Open Shared Project Setup", icon="📁", use_container_width=True)

st.info(
    "Original S-lay notebooks and static pipelay equations remain preserved. "
    "Adapters pass explicit project inputs into those sources and record source identity, "
    "solver controls and results. All outputs remain REVIEW REQUIRED."
)
st.markdown(
    "[S-lay source-to-variable map](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/engineering_validation/ROBOTIC_SLAY_SOURCE_TO_VARIABLE_MAP.md) · "
    "[Saved baseline and sensitivity register](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/engineering_validation/fixtures/robotic_slay_saved_baseline.json)"
)

tab_slay, tab_stinger, tab_ga = st.tabs([
    "S-lay v8a Dynamic Solver",
    "S-lay v8b Stinger Audit",
    "Pipelay Profile Optimization (GA)",
])

with tab_slay:
    st.subheader("Original S-lay v8a dynamic notebook")
    st.markdown(
        "Source: [robotic_pipe_v8a_S_lay.ipynb](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb)"
    )
    st.warning(
        "The saved notebook execution for its 12-segment reference case took about 26 minutes. "
        "The adapter now recovers acceleration using the actual adaptive solve_ivp time intervals "
        "and reports force at interval midpoints. This is a post-processing correction, not "
        "independent physical validation. Use the dedicated long-run workflow for mesh/time-step cases."
    )
    st.markdown(
        "[Run long-duration S-lay validation in GitHub Actions](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/workflows/robotic-slay-long-run.yml) · "
        "[Review v8b stinger coupling proposal](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/engineering_validation/ROBOTIC_SLAY_V8B_STINGER_COUPLING_PROPOSAL.md)"
    )
    st.markdown("**Initial catenary mesh reference (geometry only; not dynamic convergence)**")
    mesh_reference_rows = []
    for n_segments in (12, 24, 42):
        mesh_case = catenary_profile_reference(SLayProjectInputs(), segments=n_segments)
        mesh_reference_rows.append({
            "Segments": n_segments,
            "Min chord (m)": mesh_case["minimum_chord_length_m"],
            "Max chord (m)": mesh_case["maximum_chord_length_m"],
            "Max midpoint deviation (m)": mesh_case["maximum_midpoint_chord_deviation_m"],
        })
    st.dataframe(mesh_reference_rows, use_container_width=True, hide_index=True)
    st.caption("The initial catenary chord approximation refines with N. Dynamic response mesh/time-step sensitivity still requires long-run execution and review.")
    with st.form("slay_v8a_project_run"):
        st.markdown("**A. Pipe, water depth and initial condition**")
        c1, c2, c3 = st.columns(3)
        with c1:
            segments = st.number_input("Pipe segments N", min_value=6, max_value=80, value=12, step=1)
            submerged_mass = st.number_input("Submerged pipe mass / length (kg/m)", min_value=0.001, value=179.7, format="%.4f")
            water_depth = st.number_input("Water depth (m)", min_value=0.01, value=34.0, format="%.3f")
        with c2:
            initial_tension = st.number_input("Initial horizontal tension (N)", min_value=1.0, value=1515000.0, step=10000.0)
            duration = st.number_input("Simulation duration (s)", min_value=0.1, value=5.0, step=0.5)
            dp_start = st.number_input("DP control start time (s)", min_value=0.0, value=1.0, step=0.1)
        with c3:
            vessel_mass = st.number_input("Vessel mass (kg)", min_value=1.0, value=39989000.0, step=100000.0)
            hull_length = st.number_input("Hull length (m)", min_value=0.1, value=169.0, step=1.0)
            vessel_cg = st.number_input("Vessel Xg (m)", min_value=0.0, value=78.0, step=1.0)

        with st.expander("B. Advanced pipe, vessel and control inputs", expanded=False):
            a1, a2, a3 = st.columns(3)
            with a1:
                water_density = st.number_input("Water density (kg/m³)", min_value=0.1, value=1025.0)
                pipe_od = st.number_input("Pipe OD (m)", min_value=0.001, value=0.508, format="%.5f")
                wall = st.number_input("Pipe wall thickness (m)", min_value=0.0001, value=0.033, format="%.5f")
                steel_E = st.number_input("Steel E (Pa)", min_value=1.0, value=207e9, format="%.4e")
            with a2:
                cd_links = st.number_input("Link drag coefficient", min_value=0.0, value=0.87, format="%.4f")
                cd_end = st.number_input("End drag coefficient", min_value=0.0, value=1.6, format="%.4f")
                waterplane = st.number_input("Vessel waterplane area (m²)", min_value=0.1, value=6000.0)
                fip = st.number_input("Vessel restoring parameter fip", min_value=0.1, value=1e12, format="%.4e")
            with a3:
                tau_qn = st.number_input("Water-level control tension (N)", value=600000.0, step=10000.0)
                tau_wave = st.number_input("Wave generalized force (N)", value=-900000.0, step=10000.0)
                kp = st.number_input("DP proportional gain kp", min_value=0.0, value=29500.0)
                kd = st.number_input("DP derivative gain kd", min_value=0.0, value=25000.0)

        st.markdown("**C. Time-integration controls**")
        t1, t2, t3 = st.columns(3)
        with t1:
            rtol = st.number_input("Relative tolerance", min_value=1e-9, value=1e-3, format="%.2e")
        with t2:
            atol = st.number_input("Absolute tolerance", min_value=1e-12, value=1e-6, format="%.2e")
        with t3:
            max_step = st.number_input("Maximum time step (s); 0 = SciPy default", min_value=0.0, value=0.0, step=0.01)
        timeout = st.number_input("Per-cell notebook timeout (s)", min_value=60, max_value=7200, value=3600, step=60)
        acknowledge = st.checkbox(
            "I understand this executes the original notebook, may take a long time, and is not a validated design result."
        )
        run_slay = st.form_submit_button("Run original S-lay v8a notebook", type="primary", disabled=not bool(project_id))

    if run_slay:
        if not acknowledge:
            st.error("Please acknowledge the long-running research execution and engineering limitations.")
        else:
            inputs = SLayProjectInputs(
                segments=int(segments),
                submerged_pipe_mass_per_length_kg_m=float(submerged_mass),
                water_depth_m=float(water_depth),
                initial_horizontal_tension_N=float(initial_tension),
                vessel_mass_kg=float(vessel_mass),
                hull_length_m=float(hull_length),
                vessel_cg_x_m=float(vessel_cg),
                drag_coefficient_links=float(cd_links),
                drag_coefficient_end=float(cd_end),
                water_density_kg_m3=float(water_density),
                pipe_outer_diameter_m=float(pipe_od),
                pipe_wall_thickness_m=float(wall),
                steel_modulus_Pa=float(steel_E),
                duration_s=float(duration),
                dp_start_s=float(dp_start),
                waterplane_area_m2=float(waterplane),
                vessel_restoring_parameter_fip=float(fip),
                pipe_water_level_control_tension_N=float(tau_qn),
                wave_generalized_force_N=float(tau_wave),
                dp_proportional_gain=float(kp),
                dp_derivative_gain=float(kd),
            )
            controls = SLaySolverControls(
                rtol=float(rtol), atol=float(atol),
                max_step_s=float(max_step) if max_step > 0 else None,
                timeout_s=int(timeout),
            )
            try:
                project_context = {
                    "project_name": project.get("name", ""),
                    "project_code": project.get("code", ""),
                    "client": project.get("client", ""),
                    "facility_type": project.get("facility_type", ""),
                    "project_phase": project.get("phase", ""),
                    "project_revision": project.get("revision", ""),
                    "engineering_domains": project.get("engineering_domains", []),
                    "design_basis_references": project_register.get("design_basis_references", {}),
                    "input_maturity": project_register.get("input_governance", {}).get("maturity", ""),
                }
                with st.spinner("Executing the preserved S-lay v8a notebook. This may take a long time..."):
                    result = run_v8a_original_notebook(inputs, controls, project_context=project_context)
                result["record_type"] = "robotic_slay_dynamic_calculation_record"
                result["project_id"] = project_id
                st.session_state["ocean_intella_slay_v8a_result"] = result
                st.success("Notebook execution completed. Result is still REVIEW REQUIRED.")
            except (RoboticPipelayAdapterError, RoboticPipelayExecutionError, Exception) as exc:
                st.error(f"S-lay execution did not produce an accepted result: {type(exc).__name__}: {exc}")

    slay_result = st.session_state.get("ocean_intella_slay_v8a_result")
    if slay_result:
        st.divider()
        st.subheader("Latest S-lay v8a run record")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Solver success", str(slay_result.get("solver_success")))
        m2.metric("Segments", str(slay_result.get("mesh_segments")))
        m3.metric("ODE function evaluations", str(slay_result.get("function_evaluations")))
        m4.metric("Runtime", f"{slay_result.get('execution_runtime_s', 0):.1f} s")
        st.warning("Recovered dynamic top force is provisional pending correction/validation of the inherited non-uniform time post-processing.")
        st.json({
            "assessment_status": slay_result.get("assessment_status"),
            "solver_message": slay_result.get("solver_message"),
            "state_shape": slay_result.get("state_shape"),
            "source_sha256": slay_result.get("source_sha256"),
            "inputs": slay_result.get("inputs"),
            "solver_controls": slay_result.get("solver_controls"),
        })
        st.download_button(
            "Download S-lay calculation record (JSON)",
            data=json.dumps(slay_result, indent=2, ensure_ascii=False).encode("utf-8"),
            file_name=f"{project_id}_slay_v8a_calculation.json",
            mime="application/json",
        )
        try:
            pdf = build_slay_dynamic_report_pdf(slay_result, project_register)
            st.download_button(
                "Download S-lay calculation report (PDF)", data=pdf,
                file_name=f"{project_id}_slay_v8a_report.pdf", mime="application/pdf",
            )
        except Exception as exc:
            st.info(f"PDF export is not available: {exc}")

with tab_stinger:
    st.subheader("Original S-lay v8b with stinger")
    st.markdown(
        "Source: [robotic_pipe_v8b_S_lay_with_stinger.ipynb](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb)"
    )
    st.error(
        "Execution is blocked pending source correction and independent review. "
        "The notebook defines stinger_state() and tau_stinger(), but the inspected "
        "static_func() and dynamic_func() do not assemble tau_stinger into their residuals. "
        "The stored dynamic run also ends in KeyboardInterrupt during numdifftools evaluation."
    )
    st.markdown(
        "The saved roller-reaction and tip-clearance values are diagnostic snapshots only; "
        "they are not evidence of a coupled pipe–stinger equilibrium. The notebook also "
        "defines solve_static() continuation but subsequently calls fsolve() directly."
    )
    st.caption("No stinger equation has been silently modified. A coupled implementation requires an audited change request and new independent benchmarks.")

with tab_ga:
    st.subheader("Project-scoped Pipelay Profile Optimization")
    st.markdown(
        "The GA adapter calls the original static_pipelay.py solver unchanged through "
        "the validated adapter, and uses the preserved DEAP elitism helper. The legacy "
        "GA script itself remains unchanged; its embedded pipe/environment defaults are "
        "replaced by explicit project inputs in this controlled workflow."
    )
    st.markdown(
        "[Original GA source](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py) · "
        "[Original static solver](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/pipelay_profile_optimization/static_pipelay.py)"
    )
    with st.form("pipelay_ga_project_form"):
        st.markdown("**A. Project pipe and coating data — legacy example values, replace with approved project data**")
        g1, g2, g3 = st.columns(3)
        with g1:
            od_mm = st.number_input("Steel pipe OD (mm)", min_value=0.1, value=323.9)
            wall_mm = st.number_input("Steel wall thickness (mm)", min_value=0.01, value=14.2)
            young_gpa = st.number_input("Young's modulus (GPa)", min_value=0.1, value=207.0)
            smys_mpa = st.number_input("SMYS (MPa)", min_value=0.1, value=358.0)
        with g2:
            rho_steel = st.number_input("Steel density (kg/m³)", min_value=0.1, value=7850.0)
            fbe_mm = st.number_input("FBE thickness (mm)", min_value=0.0, value=0.5)
            rho_fbe = st.number_input("FBE density (kg/m³)", min_value=0.1, value=1300.0)
        with g3:
            concrete_mm = st.number_input("Concrete coating thickness (mm)", min_value=0.0, value=50.0)
            rho_concrete = st.number_input("Concrete density (kg/m³)", min_value=0.1, value=2250.0)
            depth_m = st.number_input("Water depth (m)", min_value=0.1, value=50.0)
            rho_seawater = st.number_input("Seawater density (kg/m³)", min_value=0.1, value=1025.0)
        roller_friction = st.number_input("Roller friction coefficient", min_value=0.0, value=0.1, format="%.4f")

        st.markdown("**B. Genetic algorithm configuration**")
        h1, h2, h3 = st.columns(3)
        with h1:
            population = st.number_input("Population size", min_value=4, max_value=2000, value=250, step=10)
            generations = st.number_input("Generations", min_value=1, max_value=1000, value=50, step=5)
        with h2:
            crossover = st.number_input("Crossover probability", min_value=0.0, max_value=1.0, value=0.9, step=0.05)
            mutation = st.number_input("Mutation probability", min_value=0.0, max_value=1.0, value=0.5, step=0.05)
        with h3:
            seed = st.number_input("Random seed", min_value=0, value=42, step=1)
            penalty = st.number_input("Legacy constraint penalty multiplier", min_value=1.01, value=10.0, step=1.0)

        st.markdown("**C. Legacy screening constraints — not code acceptance limits**")
        q1, q2, q3 = st.columns(3)
        with q1:
            tts_min = st.number_input("Touchdown stress ratio minimum", min_value=0.0, value=0.3, step=0.05)
        with q2:
            tts_max = st.number_input("Touchdown stress ratio maximum", min_value=0.0, value=0.6, step=0.05)
        with q3:
            tops_max = st.number_input("Barge steel stress ratio maximum", min_value=0.0, value=0.9, step=0.05)

        st.caption("Search bounds remain the original GA source bounds and are recorded in the result: thetaPT 0–5°, LFL 80–150 m, RB 100–250 m, ELPT 5–15 m, LPT 5–20 m, ELWL 3–20 m, LMP 2–10 m, RS 100–250 m, CL 40–80 m.")
        run_ga = st.form_submit_button("Run project pipelay GA optimization", type="primary", disabled=not bool(project_id))

    if run_ga:
        try:
            design_refs = project_register.get("design_basis_references", {})
            input_governance = project_register.get("input_governance", {})
            ga_project = PipelayGAProjectInputs(
                project_id=project_id,
                project_revision=str(project.get("revision", "")),
                client=str(project.get("client", "")),
                facility_type=str(project.get("facility_type", "")),
                project_phase=str(project.get("phase", "")),
                engineering_domains=", ".join(project.get("engineering_domains", [])),
                design_basis_reference=str(design_refs.get("design_basis", "")),
                metocean_reference=str(design_refs.get("metocean", "")),
                input_maturity=str(input_governance.get("maturity", "")),
                ODs=float(od_mm), ts=float(wall_mm), Es=float(young_gpa), SMYS=float(smys_mpa),
                rho_s=float(rho_steel), tFBE=float(fbe_mm), rhoFBE=float(rho_fbe),
                tconc=float(concrete_mm), rho_conc=float(rho_concrete),
                d=float(depth_m), rho_sea=float(rho_seawater), mu_roller=float(roller_friction),
            )
            ga_config = PipelayGAConfig(
                population_size=int(population), generations=int(generations),
                crossover_probability=float(crossover), mutation_probability=float(mutation),
                random_seed=int(seed),
            )
            ga_constraints = PipelayGAConstraints(
                touchdown_stress_ratio_min=float(tts_min),
                touchdown_stress_ratio_max=float(tts_max),
                barge_stress_ratio_max=float(tops_max),
                penalty_multiplier=float(penalty),
            )
            with st.spinner("Running the project-scoped GA and original static solver..."):
                ga_result = run_project_pipelay_ga(
                    ga_project, config=ga_config, constraints=ga_constraints,
                )
            st.session_state["ocean_intella_pipelay_ga_result"] = ga_result
            st.success("GA run completed. Result remains preliminary and REVIEW REQUIRED.")
        except Exception as exc:
            st.error(f"GA workflow did not complete: {type(exc).__name__}: {exc}")

    ga_result = st.session_state.get("ocean_intella_pipelay_ga_result")
    if ga_result:
        st.divider()
        st.subheader("Latest project GA calculation record")
        o1, o2, o3 = st.columns(3)
        best_top_tension = ga_result["objective"].get("best_top_tension_kN")
        o1.metric("Best top tension", f"{best_top_tension:,.3f} kN" if best_top_tension is not None else "Unavailable")
        o2.metric("Fitness", f"{ga_result['objective']['best_fitness_kN']:,.3f} kN")
        o3.metric("Evaluations", f"{ga_result['evaluation_count']:,}")
        if best_top_tension is None:
            st.warning("No candidate produced an accepted finite solver result. The best fitness is a rejection penalty, not a tension result.")
        st.write("**Best candidate parameters**")
        st.dataframe(ga_result["search_parameters"], use_container_width=True)
        st.write("**Legacy solver result**")
        st.json(ga_result["best_candidate"])
        st.line_chart({
            "best fitness (kN)": [x["best_fitness_kN"] for x in ga_result["generation_history"]],
            "mean fitness (kN)": [x["mean_fitness_kN"] for x in ga_result["generation_history"]],
        })
        st.download_button(
            "Download GA calculation record (JSON)",
            data=json.dumps(ga_result, indent=2, ensure_ascii=False).encode("utf-8"),
            file_name=f"{project_id}_pipelay_ga_calculation.json",
            mime="application/json",
        )
        try:
            ga_pdf = build_pipelay_ga_report_pdf(ga_result, project_register)
            st.download_button(
                "Download GA calculation report (PDF)", data=ga_pdf,
                file_name=f"{project_id}_pipelay_ga_report.pdf", mime="application/pdf",
            )
        except Exception as exc:
            st.info(f"PDF export is not available: {exc}")

st.divider()
st.subheader("Integration and validation status")
status_rows = [
    ("S-lay v8a source-to-variable map", "Documented; in-memory input adapter implemented"),
    ("S-lay v8a original solver execution", "Opt-in notebook execution; saved baseline not yet freshly reproduced"),
    ("S-lay v8a mesh/time-step study", "Study runner available; full study not yet executed"),
    ("S-lay v8b stinger", "Blocked: stinger force not assembled in static/dynamic residual"),
    ("Static pipelay", "Existing validated adapter retained"),
    ("Pipelay GA", "Project inputs, bounds, objective, constraints and run record integrated"),
    ("J-lay", "Source mapping required; no matching source found in inspected repository tree"),
]
st.table([{"Engine": a, "Status": b} for a, b in status_rows])
st.error(
    "REVIEW REQUIRED · No design acceptance or offshore operational authorization. "
    "Legacy friction direction, stress equations, stinger coupling, dynamic post-processing, "
    "mesh/time convergence and independent physical benchmarks remain open."
)
