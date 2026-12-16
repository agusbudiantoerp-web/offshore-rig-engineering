"""Stage 4 · FEM load cases, structural response and stress visualization."""
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import (
    build_load_case, solve_load_case, combine_load_cases, member_stress_envelope,
)

st.set_page_config(page_title="FEM Load Cases & Structural Response", page_icon="🌊", layout="wide")
st.title("Stage 4 · FEM Load Cases & Structural Response")
st.caption("Canonical Stage 1–2 model · Linear static 3D frame · SI units")

model=st.session_state.get("main_structure_model")
if not isinstance(model,dict):
    st.warning("Canonical model is not present in this session. Open Main Structure Model Builder, publish the assigned model, then return here.")
    st.stop()
joints=model.get("joints",[]); members=model.get("members",[]); profiles=model.get("profile_catalog",[])
if not joints or not members or not profiles:
    st.error("Canonical model is incomplete: joints, members and profiles are required.")
    st.stop()

st.info("All cases are applied to the same canonical joints and members. Load generation and linear superposition are preliminary; the page does not infer missing project inputs or select governing-code load factors.")
c1,c2,c3=st.columns(3)
c1.metric("Joints",len(joints)); c2.metric("Members",len(members)); c3.metric("Profiles",len(profiles))

signature=(tuple(str(j["joint_id"]) for j in joints),tuple(str(m["member_id"]) for m in members))
suffix=str(abs(hash(signature)))
st.subheader("1 · Support restraints")
st.caption("Six zero-displacement restraints per joint. Define physical supports before solving; an unstable model will be rejected.")
rcols=["joint_id","UX","UY","UZ","RX","RY","RZ"]
if st.session_state.get("stage4_signature")!=signature:
    st.session_state["stage4_restraints"]=pd.DataFrame([{"joint_id":j["joint_id"],**{k:False for k in rcols[1:]}} for j in joints])
    st.session_state["stage4_signature"]=signature
restraints_df=st.data_editor(st.session_state["stage4_restraints"],key="stage4_restraints_"+suffix,
    disabled=["joint_id"],hide_index=True,use_container_width=True,
    column_config={k:st.column_config.CheckboxColumn(k) for k in rcols[1:]})
st.session_state["stage4_restraints"]=restraints_df
restraints={str(row["joint_id"]):[bool(row[k]) for k in rcols[1:]] for row in restraints_df.to_dict("records")}

st.subheader("2 · Define load cases")
kind=st.selectbox("Load case type",["DEAD","LIVE","WIND","SEISMIC","WAVE_MORISON"],key="stage4_kind")
case_id=st.text_input("Load case ID",value=kind+"_01",key="stage4_case_id")
case={"case_id":case_id,"type":kind}
if kind=="DEAD":
    st.caption("Self-weight is generated from profile gross area × assigned material density × gravity. No buoyancy, marine growth, appurtenances or contents are inferred.")
elif kind=="LIVE":
    a,b,c=st.columns(3)
    case["member_load_global_N_per_m"]=[a.number_input("Live qx (N/m)",value=0.0),b.number_input("Live qy (N/m)",value=0.0),c.number_input("Live qz (N/m)",value=-1000.0)]
elif kind=="WIND":
    a,b,c,d=st.columns(4)
    case["wind_speed_m_s"]=a.number_input("Wind speed (m/s)",min_value=0.0,value=30.0)
    case["air_density_kg_m3"]=b.number_input("Air density (kg/m³)",min_value=0.1,value=1.225)
    case["drag_coefficient"]=c.number_input("Wind Cd",min_value=0.0,value=1.2)
    case["direction_global"]=[d.number_input("Wind direction X",value=1.0),st.number_input("Wind direction Y",value=0.0),st.number_input("Wind direction Z",value=0.0)]
elif kind=="SEISMIC":
    a,b,c,d=st.columns(4)
    case["ground_acceleration_m_s2"]=a.number_input("Ground acceleration (m/s²)",min_value=0.0,value=1.0)
    case["direction_global"]=[b.number_input("Seismic X",value=1.0),c.number_input("Seismic Y",value=0.0),d.number_input("Seismic Z",value=0.0)]
    st.caption("Equivalent-static inertial force from lumped member mass. Not a response-spectrum or time-history analysis.")
else:
    a,b,c,d=st.columns(4)
    case["water_depth_m"]=a.number_input("Water depth (m)",min_value=0.1,value=60.0)
    case["wave_height_m"]=b.number_input("Regular wave H (m)",min_value=0.0,value=8.0)
    case["wave_period_s"]=c.number_input("Wave period T (s)",min_value=0.1,value=12.0)
    case["still_water_level_m"]=d.number_input("Still-water level z (m)",value=0.0)
    a,b,c,d=st.columns(4)
    case["water_density_kg_m3"]=a.number_input("Seawater density (kg/m³)",min_value=1.0,value=1025.0)
    case["Cd"]=b.number_input("Morison Cd",min_value=0.0,value=1.0)
    case["Cm"]=c.number_input("Morison Cm",min_value=0.0,value=2.0)
    case["current_speed_m_s"]=d.number_input("Current speed (m/s)",min_value=0.0,value=0.0)
    a,b,c,d=st.columns(4)
    case["phase_rad"]=a.selectbox("Wave phase", [0.0,1.57079632679,3.14159265359,4.71238898038],format_func=lambda x:{0.0:"Crest (velocity peak)",1.57079632679:"Acceleration peak",3.14159265359:"Trough",4.71238898038:"Acceleration negative peak"}[x])
    case["direction_global"]=[b.number_input("Wave direction X",value=1.0),c.number_input("Wave direction Y",value=0.0),d.number_input("Wave direction Z",value=0.0)]
    st.caption("Regular linear Airy wave kinematics plus Morison drag/inertia, evaluated at submerged member integration points. Circular/box width projection is simplified; marine growth, shielding, diffraction, slamming and irregular spectra are excluded.")

if "stage4_cases" not in st.session_state or st.session_state.get("stage4_cases_signature")!=signature:
    st.session_state["stage4_cases"]=[]
    st.session_state["stage4_cases_signature"]=signature
if st.button("Add / replace load case"):
    try:
        if not case_id.strip(): raise ValueError("Load case ID cannot be blank.")
        normalized=build_load_case(model,assemble_global_stiffness({"joints":joints,"members":members,"profile_catalog":profiles}),case)
        existing=[x for x in st.session_state["stage4_cases"] if x["case_id"]!=case_id]
        existing.append({"definition":case,"preview":normalized})
        st.session_state["stage4_cases"]=existing
        st.success(f"Load case {case_id} added. It will be solved after restraints are confirmed.")
    except Exception as exc:
        st.error(f"Load case not added: {exc}")

cases=st.session_state.get("stage4_cases",[])
if cases:
    st.dataframe(pd.DataFrame([{"case_id":x["definition"]["case_id"],"type":x["definition"]["type"],
        "member_loads":len(x["preview"]["element_loads_local"]),"nodal_loads":len(x["preview"]["nodal_loads"]),
        "status":x["preview"]["engineering_status"]} for x in cases]),use_container_width=True,hide_index=True)
    if st.button("Remove all load cases"):
        st.session_state["stage4_cases"]=[]
        st.session_state.pop("stage4_results",None)
        st.rerun()

st.subheader("3 · Solve load cases")
if st.button("Assemble FEM and solve all load cases",type="primary",disabled=not cases):
    try:
        assembly=assemble_global_stiffness({"joints":joints,"members":members,"profile_catalog":profiles})
        results=[]
        for item in cases:
            load=build_load_case(model,assembly,item["definition"])
            results.append(solve_load_case(assembly,load,restraints))
        st.session_state["stage4_results"]=results
        st.session_state["stage4_assembly"]=assembly
        st.session_state["stage4_model_signature"]=signature
        st.success(f"{len(results)} load case(s) solved.")
    except Exception as exc:
        st.session_state.pop("stage4_results",None)
        st.error(f"Analysis not completed: {exc}")

results=st.session_state.get("stage4_results",[])
assembly=st.session_state.get("stage4_assembly")
if results and assembly and st.session_state.get("stage4_model_signature")==signature:
    st.divider()
    st.subheader("4 · Structural response")
    summary=[]
    for res in results:
        stresses=member_stress_envelope(model,assembly,res)
        summary.append({"case_id":res["case_id"],"max_displacement_m":max(float(np.linalg.norm(v[:3])) for v in res["joint_displacements"].values()),
            "max_member_stress_MPa":max((x["stress_MPa"] for x in stresses),default=0.0),
            "free_equilibrium_residual":res["free_equilibrium_residual_ratio"]})
    st.dataframe(pd.DataFrame(summary),use_container_width=True,hide_index=True)
    labels=[r["case_id"] for r in results]
    selected=st.selectbox("Response case for detailed output",labels,key="stage4_selected_case")
    chosen=next(r for r in results if r["case_id"]==selected)
    stress=member_stress_envelope(model,assembly,chosen)
    st.markdown("**Member end actions (local axes)**")
    action_rows=[]
    for row in chosen["member_responses"]:
        vals=np.asarray(row["end_actions_local_N_Nm"]).reshape(2,6)
        action_rows.append({"member_id":row["member_id"],"N_start_N":vals[0,0],"Vy_start_N":vals[0,1],"Vz_start_N":vals[0,2],
            "T_start_Nm":vals[0,3],"My_start_Nm":vals[0,4],"Mz_start_Nm":vals[0,5],
            "N_end_N":vals[1,0],"Vy_end_N":vals[1,1],"Vz_end_N":vals[1,2],
            "T_end_Nm":vals[1,3],"My_end_Nm":vals[1,4],"Mz_end_Nm":vals[1,5]})
    st.dataframe(pd.DataFrame(action_rows),use_container_width=True,hide_index=True)
    st.markdown("**End-section elastic axial + biaxial bending stress check**")
    st.dataframe(pd.DataFrame(stress),use_container_width=True,hide_index=True)
    st.markdown("**3D member stress visualization**")
    node={str(j["joint_id"]):j for j in joints}
    stress_map={x["member_id"]:x["stress_MPa"] for x in stress}
    fig=go.Figure()
    for m in members:
        a=node[str(m["start_joint"])]; b=node[str(m["end_joint"])]
        val=stress_map[str(m["member_id"])]
        fig.add_trace(go.Scatter3d(x=[a["x_m"],b["x_m"]],y=[a["y_m"],b["y_m"]],z=[a["z_m"],b["z_m"]],
            mode="lines",line={"width":8,"color":[val,val],"colorscale":"Turbo","cmin":0,
            "cmax":max(1.0,max(stress_map.values(),default=1.0)),"showscale":False},
            name=str(m["member_id"]),hovertemplate=f'{m["member_id"]}<br>Max |σ|: {val:.3f} MPa<extra></extra>'))
    fig.update_layout(scene={"aspectmode":"data","xaxis_title":"X (m)","yaxis_title":"Y (m)","zaxis_title":"Z (m)"},
        height=620,showlegend=False,margin={"l":0,"r":0,"t":20,"b":0})
    st.plotly_chart(fig,use_container_width=True)
    st.caption("Color indicates the maximum recovered end-section elastic axial+bending stress per member. It is not a spanwise stress contour or shell/solid stress field; midspan maxima under distributed loads, shear stress and von Mises stress are not represented.")

    st.subheader("5 · Linear load combination")
    st.caption("Enter factors explicitly. This is algebraic superposition only; no governing-code combinations or dynamic combination rules are auto-selected.")
    factor_df=pd.DataFrame([{"case_id":r["case_id"],"factor":1.0} for r in results])
    factors_edit=st.data_editor(factor_df,key="stage4_factors_"+suffix,hide_index=True,use_container_width=True,disabled=["case_id"])
    combo_id=st.text_input("Combination ID",value="USER_COMB_01")
    if st.button("Calculate linear combination"):
        try:
            factor_map={str(x["case_id"]):float(x["factor"]) for x in factors_edit.to_dict("records")}
            combo=combine_load_cases(results,[factor_map[r["case_id"]] for r in results],combo_id)
            st.session_state["stage4_combination"]=combo
            st.success("Linear combination calculated.")
        except Exception as exc: st.error(f"Combination failed: {exc}")
    combo=st.session_state.get("stage4_combination")
    if combo:
        combo_stress=member_stress_envelope(model,assembly,combo)
        st.dataframe(pd.DataFrame(combo_stress),use_container_width=True,hide_index=True)
        payload={"load_case_results":results,"combination":combo,"combination_stress":combo_stress,
            "engineering_status":"REVIEW REQUIRED","model_schema":model.get("schema_version")}
        st.download_button("Export FEM load cases and response JSON",json.dumps(payload,indent=2).encode(),
            "fem_load_cases_response.json","application/json")
    st.warning("ALL RESULTS: REVIEW REQUIRED. Load definitions, submerged geometry, material density, wave theory, restraints, member load paths and load factors require project-specific engineering validation and independent benchmark review.")
