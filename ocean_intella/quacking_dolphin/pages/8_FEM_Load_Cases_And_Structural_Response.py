"""Stage 4 · FEM load cases, member force recovery and advanced stress."""
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from engineering_validation.geometry.fem_support_restraints import SUPPORT_PRESETS
from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.main_structure_model import canonical_model_signature, invalidate_stale_fem_results
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case, combine_load_cases
from engineering_validation.geometry.fem_advanced_stress import recover_member_force_diagrams, deform_member_coordinates
from engineering_validation.geometry.structural_mechanics_screening import (
    pipe_circumferential_stress_distribution, hydrostatic_external_pressure_pa,
)
from engineering_validation.geometry.fem_report_exports import export_fem_pdf, export_fem_xlsx, export_fem_docx
from engineering_validation.api_rp_2a_lrfd_fem import build_api_rp_2a_lrfd_fem_combination
from engineering_validation.api_rp_2a_lrfd_tubular_members import axial_demands_from_fem_end_actions, api_rp_2a_lrfd_tubular_axial_check

st.title("FEM Load Cases, Member Forces & Advanced Stress")
st.caption("Canonical Stage 1–2 model · Linear elastic 3D Euler–Bernoulli frame · SI units")
model=st.session_state.get("main_structure_model")
if not isinstance(model,dict):
    st.warning("Canonical model is not present. Publish the assigned model from Main Structure Model Builder first.")
    st.stop()
joints=model.get("joints",[]); members=model.get("members",[]); profiles=model.get("profile_catalog",[])
if not joints or not members or not profiles:
    st.error("Canonical model requires joints, members and profile catalog."); st.stop()
st.info("One canonical model is used for all cases. Results are preliminary and remain REVIEW REQUIRED.")
a,b,c=st.columns(3); a.metric("Joints",len(joints)); b.metric("Members",len(members)); c.metric("Profiles",len(profiles))
signature=canonical_model_signature(model)
if invalidate_stale_fem_results(st.session_state, signature):
    st.warning("Stored FEM results were invalidated because the canonical model changed. Rebuild and solve the load cases before reviewing results.")
support_type_by_joint = st.session_state.get("main_structure_support_types", {})
restraint_signature=canonical_model_signature({
    "support_type_by_joint": support_type_by_joint,
    "joints": joints,
    "connectivity": [{"member_id":m.get("member_id"),"start_joint":m.get("start_joint"),
                      "end_joint":m.get("end_joint")} for m in members],
})
suffix=str(abs(hash(restraint_signature)))
st.subheader("1 · Support restraints")
st.caption("Assign a support preset per joint, then edit individual restrained DOFs if required. FREE is the default; support conditions are never inferred from geometry.")
cols=["joint_id","UX","UY","UZ","RX","RY","RZ"]

def _apply_support_preset(joint_id, widget_suffix):
    preset = st.session_state.get(f"s5_support_preset_{widget_suffix}_{joint_id}", "FREE")
    if preset in SUPPORT_PRESETS:
        for dof, restrained in zip(cols[1:], SUPPORT_PRESETS[preset]):
            st.session_state[f"s5_restraint_{widget_suffix}_{joint_id}_{dof}"] = bool(restrained)
if st.session_state.get("s5_signature")!=restraint_signature:
    from engineering_validation.geometry.fem_support_restraints import build_support_restraints
    valid_joint_ids = {str(j["joint_id"]) for j in joints}
    valid_supports = {str(jid): kind for jid, kind in support_type_by_joint.items()
                      if str(jid) in valid_joint_ids}
    stale_support_ids = sorted(set(map(str, support_type_by_joint)) - set(valid_supports))
    if stale_support_ids:
        st.warning("Ignored support assignments for joints no longer in the canonical model: " + ", ".join(stale_support_ids))
    support_rows = build_support_restraints(joints, valid_supports)
    st.session_state["s5_restraints"]=pd.DataFrame(support_rows, columns=cols)
    st.session_state["s5_signature"]=restraint_signature
# Use native, individually labelled checkboxes instead of a canvas-backed data
# editor. This is more accessible and makes each of the six restrained DOFs
# explicit and reliably testable in browser automation.
stored=st.session_state["s5_restraints"].set_index("joint_id").to_dict("index")
header=st.columns([1.5,1,1,1,1,1,1])
header[0].markdown("**Joint**")
for idx,dof in enumerate(cols[1:],start=1):
    header[idx].markdown(f"**{dof}**")
restraint_rows=[]
for joint in joints:
    jid=str(joint["joint_id"])
    row=st.columns([1.8,1.5,1,1,1,1,1,1])
    row[0].markdown(f"**{jid}**")
    current = tuple(bool(stored.get(jid,{}).get(dof,False)) for dof in cols[1:])
    matching = next((name for name, flags in SUPPORT_PRESETS.items() if tuple(flags) == current), "CUSTOM")
    preset_key=f"s5_support_preset_{suffix}_{jid}"
    if preset_key not in st.session_state:
        st.session_state[preset_key] = matching
    row[1].selectbox(
        f"{jid} support preset", ["FREE","PINNED","FIXED","ROLLER_Z","CUSTOM"],
        key=preset_key, label_visibility="collapsed",
        on_change=_apply_support_preset, args=(jid,suffix),
    )
    values={"joint_id":jid}
    for idx,dof in enumerate(cols[1:],start=2):
        key=f"s5_restraint_{suffix}_{jid}_{dof}"
        values[dof]=row[idx].checkbox(
            f"{jid} · {dof}", value=bool(stored.get(jid,{}).get(dof,False)),
            key=key, label_visibility="collapsed",
        )
    restraint_rows.append(values)
rdf=pd.DataFrame(restraint_rows,columns=cols)
st.session_state["s5_restraints"]=rdf
restraints={str(r["joint_id"]):[bool(r[k]) for k in cols[1:]] for r in rdf.to_dict("records")}
support_state_signature=canonical_model_signature(restraints)
if st.session_state.get("s5_support_state_signature") != support_state_signature:
    if "s5_support_state_signature" in st.session_state:
        for stale_key in ("s5_solved","s5_assembly","s5_signature_solved",
                          "s5_restraint_signature_solved","s5_combo","s5_api_combo",
                          "s5_api_member_check"):
            st.session_state.pop(stale_key, None)
        st.warning("Support restraints changed. Previous FEM solutions and dependent combinations/checks were invalidated; solve the load cases again.")
    st.session_state["s5_support_state_signature"] = support_state_signature
st.subheader("2 · Load case definition")
kind=st.selectbox("Type",["DEAD","LIVE","WIND","SEISMIC","WAVE_MORISON"],key="s5_kind")
cid=st.text_input("Load case ID",value=kind+"_01",key="s5_cid")
case={"case_id":cid,"type":kind}
if kind=="LIVE":
    x,y,z=st.columns(3)
    case["member_load_global_N_per_m"]=[x.number_input("qx N/m",value=0.),y.number_input("qy N/m",value=0.),z.number_input("qz N/m",value=-1000.)]
elif kind=="WIND":
    x,y,z,w=st.columns(4)
    case["wind_speed_m_s"]=x.number_input("Wind speed m/s",min_value=0.,value=30.)
    case["air_density_kg_m3"]=y.number_input("Air density kg/m³",min_value=.1,value=1.225)
    case["drag_coefficient"]=z.number_input("Cd",min_value=0.,value=1.2)
    case["direction_global"]=[w.number_input("Wind X",value=1.),st.number_input("Wind Y",value=0.),st.number_input("Wind Z",value=0.)]
elif kind=="SEISMIC":
    x,y,z,w=st.columns(4)
    case["ground_acceleration_m_s2"]=x.number_input("Ground acceleration m/s²",min_value=0.,value=1.)
    case["direction_global"]=[y.number_input("Seismic X",value=1.),z.number_input("Seismic Y",value=0.),w.number_input("Seismic Z",value=0.)]
    st.caption("Equivalent-static lumped member mass only; not response spectrum or time history.")
elif kind=="WAVE_MORISON":
    x,y,z,w=st.columns(4)
    case["water_depth_m"]=x.number_input("Water depth m",min_value=.1,value=60.)
    case["wave_height_m"]=y.number_input("Regular wave H m",min_value=0.,value=8.)
    case["wave_period_s"]=z.number_input("Wave period s",min_value=.1,value=12.)
    case["still_water_level_m"]=w.number_input("SWL z m",value=0.)
    x,y,z,w=st.columns(4)
    case["water_density_kg_m3"]=x.number_input("Water density kg/m³",min_value=1.,value=1025.)
    case["Cd"]=y.number_input("Morison Cd",min_value=0.,value=1.)
    case["Cm"]=z.number_input("Morison Cm",min_value=0.,value=2.)
    case["current_speed_m_s"]=w.number_input("Current speed m/s",min_value=0.,value=0.)
    x,y,z=st.columns(3)
    case["phase_rad"]=x.selectbox("Wave phase rad",[0.,1.57079632679,3.14159265359,4.71238898038])
    case["direction_global"]=[y.number_input("Wave X",value=1.),z.number_input("Wave Y",value=0.),st.number_input("Wave Z",value=0.)]
    st.caption("Regular Airy wave + Morison drag/inertia; simplified projected width. No irregular spectra, shielding, diffraction or slamming.")
else:
    st.caption("Dead load uses gross section area × assigned density × gravity. No buoyancy, marine growth, appurtenances or contents are inferred.")

# Optional explicit joint actions are independent of generated member loads.
# These are global-axis actions in N and N·m and remain attached to this case.
manual_nodal={}
with st.expander("Manual nodal actions · FX/FY/FZ (N), MX/MY/MZ (N·m)", expanded=False):
    st.caption("Enter six global components per joint. Zero values are omitted. These actions are added to any generated effects in the selected load case.")
    for joint in joints:
        jid=str(joint["joint_id"])
        action_cols=st.columns(6)
        components=("FX","FY","FZ","MX","MY","MZ")
        values=[]
        for col,component in zip(action_cols,components):
            unit="N" if component.startswith("F") else "N·m"
            values.append(col.number_input(
                f"{jid} {component} ({unit})",value=0.0,
                key=f"s5_manual_{suffix}_{jid}_{component}",
                help=f"Global {component} action applied at joint {jid}.",
            ))
        if any(value != 0.0 for value in values):
            manual_nodal[jid]=values
case["manual_nodal_loads"]=manual_nodal

if "s5_cases" not in st.session_state or st.session_state.get("s5_case_signature")!=signature:
    st.session_state["s5_cases"]=[]; st.session_state["s5_case_signature"]=signature
if st.button("Add / replace load case"):
    try:
        if not cid.strip(): raise ValueError("Load case ID cannot be blank.")
        ass=assemble_global_stiffness(model); normalized=build_load_case(model,ass,case)
        st.session_state["s5_cases"]=[q for q in st.session_state["s5_cases"] if q["case_id"]!=cid]+[case]
        st.success("Load case added.")
    except Exception as exc: st.error(str(exc))
cases=st.session_state["s5_cases"]
if cases: st.dataframe(pd.DataFrame(cases),use_container_width=True)
if st.button("Assemble FEM and solve all load cases",type="primary",disabled=not cases):
    try:
        ass=assemble_global_stiffness(model); solved=[]
        for lc in cases:
            load=build_load_case(model,ass,lc)
            solved.append({"result":solve_load_case(ass,load,restraints),"load":load})
        st.session_state["s5_solved"]=solved; st.session_state["s5_assembly"]=ass; st.session_state["s5_signature_solved"]=signature
        st.session_state["s5_restraint_signature_solved"]=support_state_signature
        st.success("Load cases solved.")
    except Exception as exc:
        st.session_state.pop("s5_solved",None); st.error("Analysis failed: "+str(exc))
solved=st.session_state.get("s5_solved",[])
ass=st.session_state.get("s5_assembly")
if (solved and ass is not None
        and st.session_state.get("s5_signature_solved")==signature
        and st.session_state.get("s5_restraint_signature_solved")==support_state_signature):
    results=[x["result"] for x in solved]; loads=[x["load"] for x in solved]
    connectivity=ass.get("connectivity_diagnostic", {})
    geometry_quality=ass.get("geometry_quality_diagnostic", {})
    stiffness_scales=ass.get("member_stiffness_scale_diagnostic", {})
    with st.expander("Model connectivity diagnostics", expanded=True):
        st.caption("Graph topology only: this check identifies disconnected components and isolated joints. It does not establish structural stability.")
        st.json(connectivity)
    with st.expander("Geometry quality diagnostics", expanded=True):
        st.caption("Screening for near-coincident joints and unusually short members relative to the model bounding-box diagonal. Thresholds are configurable in the diagnostic API; findings require engineering review.")
        st.json(geometry_quality)
    with st.expander("Member stiffness scale comparison", expanded=False):
        st.caption("Compares EA/L and 12EI/L³ indicators separately across members. Large spreads flag modelling/mesh review; they are not universal pass/fail limits or a substitute for global matrix conditioning.")
        st.json(stiffness_scales)
    diagrams={}; stresses={}
    for r,l in zip(results,loads):
        diagrams[str(r["case_id"])]=recover_member_force_diagrams(model,ass,r,l)
        stresses[str(r["case_id"])]=diagrams[str(r["case_id"])]
    summary=[]
    for r in results:
        ds=diagrams[str(r["case_id"])]
        summary.append({"case_id":r["case_id"],"max_displacement_m":max(np.linalg.norm(v[:3]) for v in r["joint_displacements"].values()),
            "max_von_mises_estimate_MPa":max((max(d["max_von_mises_Pa"])/1e6 for d in ds),default=0.),
            "free_equilibrium_residual":r["free_equilibrium_residual_ratio"],
            "global_force_residual_N":r.get("global_equilibrium",{}).get("force_residual_N"),
            "global_moment_residual_Nm":r.get("global_equilibrium",{}).get("moment_residual_Nm"),
            "rigid_body_modes_remaining":(r.get("stability_diagnostic") or {}).get("rigid_body_modes_remaining"),
            "stiffness_condition_number_scaled":(r.get("numerical_conditioning") or {}).get("scaled_condition_number"),
            "stiffness_numerical_rank":(r.get("numerical_conditioning") or {}).get("numerical_rank"),
            "stiffness_matrix_size":(r.get("numerical_conditioning") or {}).get("matrix_size"),
            "stiffness_near_singular":(r.get("numerical_conditioning") or {}).get("near_singular")})
    st.subheader("3 · Structural response summary")
    st.caption("Solved load cases: " + ", ".join(str(result["case_id"]) for result in results))
    st.dataframe(pd.DataFrame(summary),use_container_width=True)
    with st.expander("Numerical conditioning diagnostics", expanded=True):
        st.caption("Diagonal-equilibrated free-stiffness spectrum. This is a numerical diagnostic, not a structural capacity or code-compliance check.")
        conditioning_rows=[]
        for result in results:
            diag=result.get("numerical_conditioning") or {}
            conditioning_rows.append({
                "case_id":result["case_id"],
                "matrix_size":diag.get("matrix_size"),
                "numerical_rank":diag.get("numerical_rank"),
                "scaled_min_eigenvalue":diag.get("scaled_min_eigenvalue"),
                "scaled_max_eigenvalue":diag.get("scaled_max_eigenvalue"),
                "scaled_condition_number":diag.get("scaled_condition_number"),
                "near_singular":diag.get("near_singular"),
                "status":diag.get("engineering_status","REVIEW REQUIRED"),
            })
        st.dataframe(pd.DataFrame(conditioning_rows),use_container_width=True)
    circumferential_report = None
    labels=[str(r["case_id"]) for r in results]
    selected=st.selectbox("Detailed response",labels)
    chosen=next(r for r in results if str(r["case_id"])==selected)
    ds=diagrams[selected]
    mid=st.selectbox("Member force / stress diagram",[d["member_id"] for d in ds])
    d=next(x for x in ds if x["member_id"]==mid)
    force=go.Figure()
    for key,label in [("N_N","N"),("Vy_N","Vy"),("Vz_N","Vz"),("T_Nm","T"),("My_Nm","My"),("Mz_Nm","Mz")]:
        force.add_trace(go.Scatter(x=d["x_m"],y=d[key],mode="lines",name=label))
    force.update_layout(height=420,xaxis_title="Position along member (m)",yaxis_title="Local resultant (N / Nm)",hovermode="x unified")
    st.subheader("4 · Spanwise member force diagrams"); st.plotly_chart(force,use_container_width=True)
    st.subheader("4A · Recovered member end actions")
    st.caption("Values are recovered at the member START and END stations in the member local axes. They are reported alongside, not instead of, the spanwise diagrams.")
    end_action_rows=[]
    for end_label, station_index in (("START",0),("END",-1)):
        end_action_rows.append({
            "case_id": selected,
            "member_id": mid,
            "end": end_label,
            "x_m": float(d["x_m"][station_index]),
            "N_N": float(d["N_N"][station_index]),
            "Vy_N": float(d["Vy_N"][station_index]),
            "Vz_N": float(d["Vz_N"][station_index]),
            "T_Nm": float(d["T_Nm"][station_index]),
            "My_Nm": float(d["My_Nm"][station_index]),
            "Mz_Nm": float(d["Mz_Nm"][station_index]),
        })
    st.dataframe(pd.DataFrame(end_action_rows), use_container_width=True, hide_index=True)
    member_by_id = {str(item["member_id"]): item for item in members}
    profile_by_id = {str(item["profile_id"]): item for item in profiles}
    selected_member_row = member_by_id.get(str(mid), {})
    selected_profile = profile_by_id.get(str(selected_member_row.get("profile_id")), selected_member_row)
    if str(selected_profile.get("section_shape", "")).upper() == "PIPE":
        st.subheader("5A · PIPE circumferential normal-stress distribution")
        st.caption("Signed elastic section-point stress from the selected FEM member station. This is not shell stress, tubular collapse capacity, or an API resistance check.")
        station_index = st.slider(
            "Longitudinal station index",
            min_value=0, max_value=len(d["x_m"]) - 1,
            value=len(d["x_m"]) // 2,
            key=f"s5_pipe_station_{selected}_{mid}",
        )
        angular_count = st.selectbox(
            "Circumferential sampling points",
            [72, 144, 288, 576], index=1,
            key=f"s5_pipe_angular_count_{selected}_{mid}",
        )
        pressure_col_1, pressure_col_2 = st.columns(2)
        internal_pressure_mpa = pressure_col_1.number_input(
            "Internal pressure (MPa)", min_value=0.0, max_value=1000.0,
            value=0.0, step=0.1, format="%.3f",
            key=f"s5_pipe_internal_pressure_{selected}_{mid}",
        )
        external_pressure_mpa = pressure_col_2.number_input(
            "External pressure (MPa)", min_value=0.0, max_value=1000.0,
            value=0.0, step=0.1, format="%.3f",
            key=f"s5_pipe_external_pressure_{selected}_{mid}",
        )
        effective_external_pressure_mpa = float(external_pressure_mpa)
        pressure_input_basis = "MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE"
        selected_case_config = next(
            (item for item in cases if str(item.get("case_id")) == str(selected)),
            {},
        )
        if str(selected_case_config.get("type", "")).upper() == "WAVE_MORISON":
            use_hydrostatic = st.checkbox(
                "Derive external hydrostatic pressure from this WAVE_MORISON case",
                value=False,
                key=f"s5_pipe_hydrostatic_{selected}_{mid}",
                help="Uses rho*g*max(SWL-z, 0) at the selected member station. This is a gauge-pressure membrane input only; it does not add a new FEM load.",
            )
            if use_hydrostatic:
                joint_by_id = {str(item["joint_id"]): item for item in joints}
                start_joint = joint_by_id[str(selected_member_row["start_joint"])]
                end_joint = joint_by_id[str(selected_member_row["end_joint"])]
                ratio = float(d["x_over_L"][station_index])
                station_z_m = (
                    float(start_joint["z_m"])
                    + ratio * (float(end_joint["z_m"]) - float(start_joint["z_m"]))
                )
                water_density = float(selected_case_config.get("water_density_kg_m3", 1025.0))
                still_water_level = float(selected_case_config.get("still_water_level_m", 0.0))
                water_depth = float(selected_case_config.get("water_depth_m", 0.0))
                external_pressure_pa = hydrostatic_external_pressure_pa(
                    station_z_m, still_water_level, water_density,
                    water_depth_m=water_depth,
                )
                effective_external_pressure_mpa = external_pressure_pa / 1e6
                pressure_input_basis = (
                    "DERIVED_GAUGE_HYDROSTATIC_FROM_WAVE_MORISON_CASE:"
                    f"{selected};z_m={station_z_m:.6g};SWL_m={still_water_level:.6g};"
                    f"rho_kg_m3={water_density:.6g};depth_m={water_depth:.6g}"
                )
                st.metric("Derived external hydrostatic pressure", f"{effective_external_pressure_mpa:.6f} MPa")
                st.caption(
                    f"Station elevation z = {station_z_m:.4f} m; SWL = {still_water_level:.4f} m. "
                    "Gauge pressure is rho·g·max(SWL − z, 0)."
                )
        st.caption("Pressure contributes only to the thin-wall membrane stress estimate. It does not create additional FEM forces or check external-pressure collapse.")
        try:
            circumferential = pipe_circumferential_stress_distribution(
                selected_profile,
                axial_force_N=float(d["N_N"][station_index]),
                My_Nm=float(d["My_Nm"][station_index]),
                Mz_Nm=float(d["Mz_Nm"][station_index]),
                Vy_N=float(d["Vy_N"][station_index]),
                Vz_N=float(d["Vz_N"][station_index]),
                T_Nm=float(d["T_Nm"][station_index]),
                internal_pressure_pa=float(internal_pressure_mpa) * 1e6,
                external_pressure_pa=float(effective_external_pressure_mpa) * 1e6,
                station_count=int(angular_count),
            )
            circumferential_report = {
                **circumferential,
                "case_id": selected,
                "member_id": str(mid),
                "station_index": int(station_index),
                "x_m": float(d["x_m"][station_index]),
                "axial_force_N": float(d["N_N"][station_index]),
                "My_Nm": float(d["My_Nm"][station_index]),
                "Mz_Nm": float(d["Mz_Nm"][station_index]),
                "Vy_N": float(d["Vy_N"][station_index]),
                "Vz_N": float(d["Vz_N"][station_index]),
                "T_Nm": float(d["T_Nm"][station_index]),
                "internal_pressure_pa": float(internal_pressure_mpa) * 1e6,
                "external_pressure_pa": float(effective_external_pressure_mpa) * 1e6,
                "pressure_input_basis": pressure_input_basis,
                "station_count": int(angular_count),
            }
            c1, c2, c3 = st.columns(3)
            c1.metric("Maximum longitudinal tension", f'{circumferential["max_tensile_longitudinal_stress_Pa"]/1e6:.3f} MPa')
            c2.metric("Maximum longitudinal compression", f'{circumferential["max_compressive_longitudinal_stress_Pa"]/1e6:.3f} MPa')
            c3.metric("Hoop membrane stress", f'{circumferential["hoop_normal_stress_Pa"]/1e6:.3f} MPa')
            c4, _ = st.columns(2)
            c4.metric(
                "Maximum normal-stress-only von Mises",
                f'{circumferential["max_von_mises_normal_stress_only_Pa"]/1e6:.3f} MPa',
                help="Uses longitudinal and hoop normal stress only; excludes transverse and torsional shear.",
            )
            st.metric(
                "Maximum shear-inclusive PIPE von Mises estimate",
                f'{circumferential["max_von_mises_with_pipe_shear_Pa"]/1e6:.3f} MPa',
                help="Adds ideal thin-wall circular shear flow from Vy, Vz and Bredt torsion. Not a shell/solid stress field or code check.",
            )
            st.caption(
                f'Station x = {float(d["x_m"][station_index]):.4f} m · '
                f'N = {float(d["N_N"][station_index]):.4g} N · '
                f'My = {float(d["My_Nm"][station_index]):.4g} Nm · '
                f'Mz = {float(d["Mz_Nm"][station_index]):.4g} Nm · '
                f'Vy = {float(d["Vy_N"][station_index]):.4g} N · '
                f'Vz = {float(d["Vz_N"][station_index]):.4g} N · '
                f'T = {float(d["T_Nm"][station_index]):.4g} Nm · '
                f'Status: {circumferential["engineering_status"]}'
            )
            circumferential_frame = pd.DataFrame(circumferential["stations"])
            circumferential_frame["theta_deg"] = np.degrees(circumferential_frame["theta_rad"])
            circumferential_fig = go.Figure()
            circumferential_fig.add_trace(go.Scatter(
                x=circumferential_frame["theta_deg"],
                y=circumferential_frame["sigma_longitudinal_Pa"] / 1e6,
                mode="lines", name="Longitudinal normal stress",
            ))
            circumferential_fig.add_trace(go.Scatter(
                x=circumferential_frame["theta_deg"],
                y=circumferential_frame["sigma_hoop_Pa"] / 1e6,
                mode="lines", name="Hoop membrane stress",
            ))
            circumferential_fig.add_trace(go.Scatter(
                x=circumferential_frame["theta_deg"],
                y=circumferential_frame["von_mises_normal_stress_only_Pa"] / 1e6,
                mode="lines", name="Normal-stress-only von Mises",
            ))
            circumferential_fig.add_trace(go.Scatter(
                x=circumferential_frame["theta_deg"],
                y=circumferential_frame["von_mises_with_pipe_shear_Pa"] / 1e6,
                mode="lines", name="Shear-inclusive PIPE von Mises estimate",
            ))
            circumferential_fig.add_trace(go.Scatter(
                x=circumferential_frame["theta_deg"],
                y=circumferential_frame["tau_total_Pa"] / 1e6,
                mode="lines", name="Total circumferential shear",
                yaxis="y2",
            ))
            circumferential_fig.update_layout(
                height=380, xaxis_title="Circumferential angle θ (degrees)",
                yaxis_title="Stress (MPa)", hovermode="x unified",
                yaxis2={"title":"Shear stress (MPa)","overlaying":"y","side":"right","showgrid":False},
            )
            st.plotly_chart(circumferential_fig, use_container_width=True)
            st.dataframe(circumferential_frame[[
                "station_index", "theta_deg", "y_m", "z_m",
                "sigma_axial_Pa", "sigma_bending_My_Pa",
                "sigma_bending_Mz_Pa", "sigma_longitudinal_Pa",
                "sigma_hoop_Pa", "tau_transverse_Pa", "tau_torsion_Pa",
                "tau_total_Pa", "von_mises_normal_stress_only_Pa",
                "von_mises_with_pipe_shear_Pa",
            ]], use_container_width=True, hide_index=True)
            with st.expander("Circumferential stress assumptions and limitations"):
                st.json({
                    "classification": circumferential["classification"],
                    "coordinate_convention": circumferential["coordinate_convention"],
                    "limitations": circumferential["limitations"],
                    "engineering_status": circumferential["engineering_status"],
                })
        except Exception as exc:
            st.error("PIPE circumferential stress recovery blocked: " + str(exc))
    else:
        st.caption("Circumferential normal-stress distribution is available for PIPE sections only; this member uses another section shape.")

    stressfig=go.Figure()
    for key,label in [("max_abs_normal_stress_Pa","Max normal MPa"),("estimated_max_shear_stress_Pa","Estimated shear MPa"),("max_von_mises_Pa","Estimated von Mises MPa")]:
        stressfig.add_trace(go.Scatter(x=d["x_m"],y=np.asarray(d[key])/1e6,mode="lines",name=label))
    stressfig.update_layout(height=400,xaxis_title="Position along member (m)",yaxis_title="Stress MPa",hovermode="x unified")
    st.subheader("5 · Advanced beam-section stress"); st.plotly_chart(stressfig,use_container_width=True)
    st.caption("Von Mises estimate combines extreme-fibre axial+bending normal stress with approximate web shear and torsional shear. This is not a shell/solid FE stress field or code resistance check.")
    scale=st.slider("Displacement scale factor",0.,100.,10.,.5)
    node={str(j["joint_id"]):j for j in joints}
    coords=deform_member_coordinates(model,chosen,scale)
    stress3d=go.Figure()
    for m in members:
        member_id=str(m["member_id"]); row=next(q for q in ds if q["member_id"]==member_id)
        frac=np.asarray(row["x_over_L"]); p0=np.asarray(coords[member_id]["start"]); p1=np.asarray(coords[member_id]["end"])
        xyz=p0[None,:]*(1-frac[:,None])+p1[None,:]*frac[:,None]
        val=np.asarray(row["max_von_mises_Pa"])/1e6
        stress3d.add_trace(go.Scatter3d(x=xyz[:,0],y=xyz[:,1],z=xyz[:,2],mode="lines+markers",
            line={"width":9,"color":val,"colorscale":"Turbo","cmin":0,"cmax":max(1.,float(max(val))),"showscale":True,"colorbar":{"title":"VM MPa"}},
            marker={"size":2,"color":val,"colorscale":"Turbo","cmin":0,"cmax":max(1.,float(max(val)))},name=member_id,
            customdata=np.column_stack((frac,val)),hovertemplate=member_id+"<br>x/L=%{customdata[0]:.3f}<br>VM≈%{customdata[1]:.3f} MPa<extra></extra>"))
    stress3d.update_layout(scene={"aspectmode":"data","xaxis_title":"X m","yaxis_title":"Y m","zaxis_title":"Z m"},height=620,showlegend=False)
    st.subheader("6 · 3D stress contour and deformed shape"); st.plotly_chart(stress3d,use_container_width=True)
    st.caption("Deformed nodal translations are linearly interpolated along members for display. This is not the exact cubic beam deflection curve.")
    frames=[]
    for factor in [0.,.25,.5,.75,1.]:
        frame_data=[]
        for m in members:
            member_id=str(m["member_id"]); row=next(q for q in ds if q["member_id"]==member_id)
            ja=node[str(m["start_joint"])]; jb=node[str(m["end_joint"])]
            p0=np.array([ja["x_m"],ja["y_m"],ja["z_m"]]); p1=np.array([jb["x_m"],jb["y_m"],jb["z_m"]])
            ua=np.asarray(chosen["joint_displacements"][str(m["start_joint"])][:3]); ub=np.asarray(chosen["joint_displacements"][str(m["end_joint"])][:3])
            frac=np.asarray(row["x_over_L"])
            xyz=(p0+factor*scale*ua)[None,:]*(1-frac[:,None])+(p1+factor*scale*ub)[None,:]*frac[:,None]
            val=np.asarray(row["max_von_mises_Pa"])/1e6
            frame_data.append(go.Scatter3d(x=xyz[:,0],y=xyz[:,1],z=xyz[:,2],mode="lines",
                line={"width":9,"color":val,"colorscale":"Turbo","cmin":0,"cmax":max(1.,float(max(val)))}))
        frames.append(go.Frame(data=frame_data,name=f"{factor:.2f}"))
    anim=go.Figure(data=stress3d.data,frames=frames)
    slider_steps=[]
    for factor in [0.,.25,.5,.75,1.]:
        slider_steps.append({"method":"animate","label":str(factor),
            "args":[[f"{factor:.2f}"],{"mode":"immediate","frame":{"duration":0,"redraw":True}}]})
    anim.update_layout(scene=stress3d.layout.scene,height=580,
        updatemenus=[{"type":"buttons","buttons":[{"label":"Play","method":"animate","args":[None,{"frame":{"duration":450,"redraw":True},"fromcurrent":True}]},{"label":"Pause","method":"animate","args":[[None],{"mode":"immediate","frame":{"duration":0,"redraw":False}}]}]}],
        sliders=[{"steps":slider_steps}])
    st.subheader("7 · Deformation animation"); st.plotly_chart(anim,use_container_width=True)
    st.subheader("8 · User-defined linear load combination")
    factor_df=pd.DataFrame([{"case_id":r["case_id"],"factor":1.0} for r in results])
    edited=st.data_editor(factor_df,key="s5_factors_"+suffix,disabled=["case_id"],hide_index=True)
    combo_id=st.text_input("Combination ID",value="USER_COMB_01")
    if st.button("Calculate combination"):
        try:
            fm={str(x["case_id"]):float(x["factor"]) for x in edited.to_dict("records")}
            combo=combine_load_cases(results,[fm[str(r["case_id"])] for r in results],combo_id,loads)
            st.session_state["s5_combo"]=combo
        except Exception as exc: st.error(str(exc))
    combo=st.session_state.get("s5_combo")
    all_results=list(results); all_diagrams=dict(diagrams); all_stresses=dict(stresses)
    if combo:
        combo_diagrams=recover_member_force_diagrams(model,ass,combo,combo)
        all_results.append(combo); all_diagrams[str(combo_id)]=combo_diagrams; all_stresses[str(combo_id)]=combo_diagrams
        st.dataframe(pd.DataFrame([{"member_id":x["member_id"],"max_von_mises_estimate_MPa":max(x["max_von_mises_Pa"])/1e6} for x in combo_diagrams]),use_container_width=True)
    st.subheader("9 · API RP 2A-LRFD in-place combinations")
    st.caption("Select separately solved FEM cases for each active API action. The engine applies the selected L-1 factors to the FEM member-end actions and displacements.")
    api_situation = st.selectbox("API design situation",
        ["PERMANENT_VARIABLE_ONLY", "OPERATING", "EXTREME_ADDITIVE", "EXTREME_OPPOSING"],
        key="s5_api_design_situation")
    api_exposure = st.selectbox("API exposure level",
        ["Not confirmed", "L-1", "L-2", "L-3"], key="s5_api_exposure")
    active_action_keys = {
        "PERMANENT_VARIABLE_ONLY": ["G1", "G2", "Q1", "Q2"],
        "OPERATING": ["G1", "G2", "Q1", "Q2", "Eo", "Do"],
        "EXTREME_ADDITIVE": ["G1", "G2", "Q1", "Ee", "De"],
        "EXTREME_OPPOSING": ["G1", "G2", "Q1", "Ee", "De"],
    }[api_situation]
    case_options = ["— select solved case —"] + [str(x["result"]["case_id"]) for x in solved]
    api_action_case_ids = {}
    action_cols = st.columns(3)
    for index, action_key in enumerate(active_action_keys):
        with action_cols[index % 3]:
            api_action_case_ids[action_key] = st.selectbox(
                f"{action_key} · FEM case", case_options,
                key=f"s5_api_action_{api_situation}_{action_key}")
    if "Do" in active_action_keys or "De" in active_action_keys:
        st.warning("Do/De must be independently derived equivalent quasi-static dynamic response effects where applicable. This FEM page does not generate them from time histories.")
    if st.button("Calculate API LRFD combination on FEM results",
            type="primary", disabled=not solved, key="s5_api_fem_combine"):
        try:
            if api_exposure == "Not confirmed":
                raise ValueError("Confirm the project exposure level before calculating.")
            if api_exposure != "L-1":
                raise NotImplementedError("This implementation only contains Table 9.10-1 factors for L-1. L-2/L-3 are blocked.")
            if any(value == "— select solved case —" for value in api_action_case_ids.values()):
                raise ValueError("Select a solved FEM case for every active API action.")
            result_by_id = {str(x["result"]["case_id"]): x for x in solved}
            api_results = {key: result_by_id[cid]["result"] for key, cid in api_action_case_ids.items()}
            api_loads = {key: result_by_id[cid]["load"] for key, cid in api_action_case_ids.items()}
            api_combo = build_api_rp_2a_lrfd_fem_combination(
                api_results, exposure_level=api_exposure,
                design_situation=api_situation, combination_id=f"API_{api_situation}",
                action_load_cases=api_loads)
            st.session_state["s5_api_combo"] = api_combo
            st.success("API L-1 factors applied to the selected solved FEM action results. Status remains REVIEW REQUIRED.")
        except Exception as exc:
            st.session_state.pop("s5_api_combo", None)
            st.error("API FEM combination blocked: " + str(exc))
    api_combo = st.session_state.get("s5_api_combo")
    if api_combo and api_combo.get("exposure_level") == api_exposure and api_combo.get("design_situation") == api_situation:
        api_combo_diagrams = recover_member_force_diagrams(model, ass, api_combo, api_combo)
        all_results.append(api_combo)
        all_diagrams[str(api_combo["case_id"])] = api_combo_diagrams
        all_stresses[str(api_combo["case_id"])] = api_combo_diagrams
        st.dataframe(pd.DataFrame([{"member_id":x["member_id"],
            "max_von_mises_estimate_MPa":max(x["max_von_mises_Pa"])/1e6}
            for x in api_combo_diagrams]), use_container_width=True)
        st.caption("API factors are applied to solved linear-static FEM results. Confirmed project action mapping, dynamic-equivalent action derivation, independent verification and qualified review remain outstanding.")

    st.subheader("10 · API RP 2A-LRFD Section 13.2 · Tubular axial checks")
    if api_combo:
        api_member_ids = [str(x["member_id"]) for x in api_combo["member_responses"]]
        selected_api_member = st.selectbox("Tubular member for Section 13.2 check",
            api_member_ids, key="s5_api_member_132")
        member_by_id = {str(x["member_id"]): x for x in members}
        profile_by_id = {str(x["profile_id"]): x for x in profiles}
        member_row = member_by_id[selected_api_member]
        profile_row = profile_by_id.get(str(member_row.get("profile_id")), member_row)
        material_row = member_row.get("material_properties") or profile_row
        element_row = next(x for x in ass["element_data"] if str(x["member_id"]) == selected_api_member)
        if str(profile_row.get("section_shape", "")).upper() != "PIPE":
            st.warning("Section 13.2 implementation currently supports circular PIPE only. BOX/RHS/SHS is blocked.")
        else:
            fy_mpa = material_row.get("fy_mpa", profile_row.get("fy_mpa"))
            if fy_mpa is None:
                st.warning("Yield strength fy is missing from this member's material record. Add a verified material property before checking.")
            else:
                length_m = float(element_row["length_m"])
                demand_row = next(x for x in api_combo["member_responses"] if str(x["member_id"]) == selected_api_member)
                axial_demand = axial_demands_from_fem_end_actions(demand_row["end_actions_local_N_Nm"])
                st.caption(f"Factored FEM axial envelope: tension {axial_demand['axial_tension_N']:,.3f} N · compression {axial_demand['axial_compression_N']:,.3f} N.")
                k1, k2, l1, l2 = st.columns(4)
                ky = k1.number_input("Effective length factor Ky", min_value=0.1, max_value=10.0, value=1.0, step=0.1, key="s5_api_ky")
                kz = k2.number_input("Effective length factor Kz", min_value=0.1, max_value=10.0, value=1.0, step=0.1, key="s5_api_kz")
                ly = l1.number_input("Unbraced length Ly (m)", min_value=0.1, max_value=500.0, value=length_m, key="s5_api_ly")
                lz = l2.number_input("Unbraced length Lz (m)", min_value=0.1, max_value=500.0, value=length_m, key="s5_api_lz")
                confirm_lengths = st.checkbox("I confirm Ky/Kz and Ly/Lz are project-verified restraint inputs.", key="s5_api_confirm_lengths")
                confirm_no_pressure = st.checkbox("I confirm hydrostatic pressure is absent for this compression check.", key="s5_api_no_hydrostatic")
                if st.button("Run Section 13.2.2 / 13.2.3 axial checks",
                        disabled=not (confirm_lengths and confirm_no_pressure),
                        key="s5_api_run_member_check"):
                    try:
                        member_check = api_rp_2a_lrfd_tubular_axial_check(
                            member_id=selected_api_member,
                            outer_diameter_m=float(profile_row["outer_diameter_m"]),
                            wall_thickness_m=float(profile_row["wall_thickness_m"]),
                            area_m2=float(element_row["section_properties"]["area_m2"]),
                            iy_m4=float(element_row["section_properties"]["Iy_m4"]),
                            iz_m4=float(element_row["section_properties"]["Iz_m4"]),
                            yield_strength_pa=float(fy_mpa)*1e6,
                            elastic_modulus_pa=float(element_row["E_pa"]),
                            axial_tension_n=axial_demand["axial_tension_N"],
                            axial_compression_n=axial_demand["axial_compression_N"],
                            unbraced_length_y_m=ly, unbraced_length_z_m=lz,
                            effective_length_factor_y=ky, effective_length_factor_z=kz,
                            hydrostatic_pressure_present=False)
                        st.session_state["s5_api_member_check"] = member_check
                    except Exception as exc:
                        st.error("Section 13.2 check blocked: " + str(exc))
                member_check = st.session_state.get("s5_api_member_check")
                if member_check and member_check.get("member_id") == selected_api_member:
                    st.dataframe(pd.DataFrame([
                        {"limit state":"Axial tension · Eq. 13.2-1/2",
                         "utilization":member_check["tension"]["utilization"],
                         "status":"PASS" if member_check["tension"]["pass"] else "NOT PASS"},
                        {"limit state":"Axial compression / column buckling · Eq. 13.2-3/10",
                         "utilization":member_check["compression"].get("utilization"),
                         "status":("NOT EVALUATED" if "pass" not in member_check["compression"] else
                                   ("PASS" if member_check["compression"]["pass"] else "NOT PASS"))},
                    ]), use_container_width=True)
                    st.json(member_check)
                    st.warning("Preliminary Section 13.2 implementation only. Local-buckling dimensional limits, absence of hydrostatic pressure, effective-length assumptions, independent benchmarks and qualified engineering review remain mandatory.")
    st.subheader("11 · Calculation report exports")
    try:
        pdf=export_fem_pdf(model,all_results,all_diagrams,all_stresses,combo,circumferential_report)
        xlsx=export_fem_xlsx(model,all_results,all_diagrams,all_stresses,combo,circumferential_report)
        docx=export_fem_docx(model,all_results,all_diagrams,all_stresses,combo,circumferential_report)
        x,y,z=st.columns(3)
        x.download_button("PDF report",pdf,"fem_structural_report.pdf","application/pdf",use_container_width=True)
        y.download_button("Excel report",xlsx,"fem_structural_report.xlsx","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",use_container_width=True)
        z.download_button("Word report",docx,"fem_structural_report.docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document",use_container_width=True)
    except Exception as exc: st.error("Report generation failed: "+str(exc))
    st.warning("REVIEW REQUIRED: member end releases and connection stiffness are not modelled; stress estimates use beam-section approximations. No code load factors, fatigue, buckling, P-Delta, irregular wave or response-spectrum checks are included.")
