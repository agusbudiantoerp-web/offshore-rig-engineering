"""Stage 3 · Linear 3D frame FEM foundation."""
import pandas as pd
import streamlit as st

from engineering_validation.geometry.fem_frame import assemble_global_stiffness, solve_displacements

st.set_page_config(page_title="FEM Structural Analysis Foundation", page_icon="🏗️", layout="wide")
st.title("Stage 3 · FEM Structural Analysis Foundation")
st.caption("Linear elastic 3D frame · SI units · canonical model from Stage 1–2")

model = st.session_state.get("main_structure_model")
if not isinstance(model, dict):
    st.warning("No canonical assigned model is available in this Streamlit session. Open Main Structure Model Builder, generate or edit the structure, validate assignments, then publish the assigned model.")
    st.stop()

joints = model.get("joints", [])
members = model.get("members", [])
profiles = model.get("profile_catalog", [])
if not joints or not members or not profiles:
    st.error("Canonical model is incomplete: joints, members and profile catalog are required.")
    st.stop()

st.info("FEM consumes the published joint/member/profile records directly. No redraw or duplicate geometry is created. Connection type/ID is retained as metadata; this initial solver assumes rigid member ends and does not derive joint releases or connection stiffness.")
c1,c2,c3=st.columns(3)
c1.metric("Joints",len(joints))
c2.metric("Members",len(members))
c3.metric("Profiles",len(profiles))
st.caption("Model source: "+str(model.get("model_source","USER MODEL"))+" · Schema "+str(model.get("schema_version","unknown")))

st.subheader("1 · Boundary conditions")
st.caption("Set six restrained degrees of freedom per joint. UX/UY/UZ are translations; RX/RY/RZ are rotations. All restraints are zero-displacement supports in this stage.")
restraint_columns=["joint_id","UX","UY","UZ","RX","RY","RZ"]
model_signature=(tuple(str(j["joint_id"]) for j in joints), tuple(str(m["member_id"]) for m in members))
widget_suffix=str(abs(hash(model_signature)))
if "fem_restraints" not in st.session_state or st.session_state.get("fem_model_signature") != model_signature:
    st.session_state["fem_restraints"]=pd.DataFrame([{"joint_id":j["joint_id"],"UX":False,"UY":False,"UZ":False,"RX":False,"RY":False,"RZ":False} for j in joints])
    st.session_state["fem_model_signature"]=model_signature
restraints_df=st.data_editor(st.session_state["fem_restraints"], use_container_width=True, hide_index=True,
    disabled=["joint_id"], key="fem_restraints_editor_"+widget_suffix,
    column_config={k:st.column_config.CheckboxColumn(k) for k in restraint_columns[1:]})
st.session_state["fem_restraints"]=restraints_df

st.subheader("2 · Nodal load input")
st.caption("Enter global nodal actions: Fx/Fy/Fz in N and Mx/My/Mz in N·m. Member distributed loads, self-weight, wind, wave and response-spectrum loads are not assembled in this stage.")
load_columns=["joint_id","Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm"]
if "fem_nodal_loads" not in st.session_state or st.session_state.get("fem_load_model_signature") != model_signature:
    st.session_state["fem_nodal_loads"]=pd.DataFrame([{"joint_id":j["joint_id"],"Fx_N":0.0,"Fy_N":0.0,"Fz_N":0.0,"Mx_Nm":0.0,"My_Nm":0.0,"Mz_Nm":0.0} for j in joints])
    st.session_state["fem_load_model_signature"]=model_signature
loads_df=st.data_editor(st.session_state["fem_nodal_loads"], use_container_width=True, hide_index=True,
    disabled=["joint_id"], key="fem_loads_editor_"+widget_suffix)
st.session_state["fem_nodal_loads"]=loads_df

with st.expander("Solver assumptions and limitations"):
    st.markdown("""
    - 3D, two-node, six-DOF-per-node Euler–Bernoulli frame element (12 DOF/member).
    - Gross elastic PIPE and sharp-corner BOX/RHS/SHS section properties; no local buckling/effective section reductions.
    - Rectangular hollow-section torsion uses a thin-walled closed-section Bredt approximation.
    - Linear isotropic elasticity; default Poisson ratio 0.30.
    - Rigid member-end continuity. Bolt/weld assignments do not yet create rotational/axial releases or spring stiffness.
    - No geometric stiffness, P–Delta, shear deformation, plasticity, dynamics, buckling, fatigue or code checks.
    """)

if st.button("Assemble global stiffness and solve displacement", type="primary"):
    try:
        canonical={"joints":joints,"members":members,"profile_catalog":profiles}
        assembly=assemble_global_stiffness(canonical)
        restraints={}
        for row in restraints_df.to_dict("records"):
            jid=str(row["joint_id"])
            restraints[jid]=[bool(row[k]) for k in restraint_columns[1:]]
        nodal_loads={}
        for row in loads_df.to_dict("records"):
            jid=str(row["joint_id"])
            nodal_loads[jid]=[float(row[k]) for k in load_columns[1:]]
        result=solve_displacements(assembly,nodal_loads,restraints)
        st.session_state["fem_assembly_summary"]={"dof_count":assembly["dof_count"],"element_count":len(assembly["element_data"]),
            "symmetry_error":float(abs(assembly["K_global_N_per_m"]-assembly["K_global_N_per_m"].T).max()),
            "engineering_status":"REVIEW REQUIRED"}
        st.session_state["fem_displacement_result"]=result
        st.session_state["fem_element_data"]=assembly["element_data"]
    except Exception as exc:
        st.error(f"FEM solve not completed: {exc}")
        st.session_state.pop("fem_displacement_result",None)

summary=st.session_state.get("fem_assembly_summary")
result=st.session_state.get("fem_displacement_result")
if summary and result:
    st.divider()
    st.subheader("3 · Analysis result")
    c1,c2,c3,c4=st.columns(4)
    c1.metric("Global DOF",summary["dof_count"])
    c2.metric("Elements",summary["element_count"])
    c3.metric("K symmetry error",f'{summary["symmetry_error"]:.3e}')
    c4.metric("Free equilibrium residual",f'{result["free_equilibrium_residual_ratio"]:.3e}')
    st.dataframe(pd.DataFrame([{"joint_id":jid,**{k:v for k,v in zip(["UX_m","UY_m","UZ_m","RX_rad","RY_rad","RZ_rad"],values)}} for jid,values in result["joint_displacements"].items()]),use_container_width=True,hide_index=True)
    st.markdown("**Support reactions**")
    reaction_rows=[{"joint_id":jid,**{k:v for k,v in zip(["Fx_N","Fy_N","Fz_N","Mx_Nm","My_Nm","Mz_Nm"],values)}} for jid,values in result["reactions"].items()]
    st.dataframe(pd.DataFrame(reaction_rows),use_container_width=True,hide_index=True)
    st.warning("RESULT STATUS: REVIEW REQUIRED · Linear elastic preliminary analysis only. Verify boundary conditions, load paths, member releases, material certificates, section properties and independent benchmark cases before engineering use.")
    st.download_button("Export FEM displacement result JSON",pd.Series(result).to_json(indent=2).encode(),"fem_displacement_result.json","application/json")
