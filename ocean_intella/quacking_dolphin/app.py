"""Integrated Ocean Intella workspace for offshore and onshore engineering."""
import streamlit as st

st.set_page_config(page_title="Ocean Intella | Engineering Workbench", page_icon="🌊", layout="wide", initial_sidebar_state="expanded")
st.title("🌊 Ocean Intella — Integrated Engineering Workbench")
st.caption("Offshore RIG Engineering Workbench · ONE PLATFORM · THREE ENGINEERING DOMAINS · SHARED PROJECT GOVERNANCE")
st.info("Development and research workspace. Demonstration models and preliminary calculations are not design approval or operational authorization. All engineering outputs require independent qualified review.")
st.markdown("Ocean Intella connects offshore structural engineering, offshore installation engineering and onshore structural engineering through shared project setup, traceable inputs and reporting. Calculation engines remain domain-specific and are integrated progressively; opening this hub does not execute a solver.")

offshore_structural, offshore_installation, onshore = st.columns(3, gap="large")
with offshore_structural:
    st.subheader("🏗️ A. Offshore Structural Engineering")
    st.write("Jacket and offshore frame geometry, member assignments, connections, FEM response and validation.")
    pages = [
        ("pages/0_Main_Structure_Model_Builder.py", "Manual CAD & Structure Templates", "🏗️"),
        ("pages/4_Geometry_Builder.py", "Geometry Register", "📐"),
        ("pages/6_Connection_Detail_And_Joint_Design.py", "Member, Joint & Connection Design", "🔩"),
        ("pages/7_FEM_Structural_Analysis_Foundation.py", "FEM Structural Analysis", "🧮"),
        ("pages/8_FEM_Load_Cases_And_Structural_Response.py", "Loads & Structural Response", "🌊"),
        ("pages/9_FEM_Validation_And_Design_Checks.py", "Validation & Design Checks", "🧪"),
        ("pages/1_Offshore_Structural_Benchmarks.py", "Structural Benchmarks", "📊"),
    ]
    for path, label, icon in pages:
        st.page_link(path, label=label, icon=icon, use_container_width=True)

with offshore_installation:
    st.subheader("⚓ B. Offshore Installation Engineering")
    st.write("Preserved installation calculation engines, exposed through controlled workflows as each integration is audited.")
    st.page_link("pages/12_Robotic_Pipelay_And_Optimization.py", label="Robotic S-lay/J-lay & Pipelay Optimization", icon="🤖", use_container_width=True)
    st.page_link("pages/2_Quacking_Dolphin_Pipelay_Assistant.py", label="Static Pipelay Assistant", icon="🐬", use_container_width=True)
    st.page_link("pages/5_Pipe_Properties_And_Stinger_Geometry.py", label="Pipe Properties & Stinger Geometry", icon="🧰", use_container_width=True)
    st.page_link("pages/10_Offshore_Installation_Engineering_Hub.py", label="Installation Engine Registry", icon="🗂️", use_container_width=True)
    st.markdown("**Engine families:** Robotic S-lay/J-lay · Pipelay optimization · Riser · Umbilical · Davit/single/tandem lifting · OTEC · PDE · Initiation/abandonment/recovery.")
    st.caption("Legacy assets are preserved. Notebooks not yet integrated are not represented as validated interactive modules.")

with onshore:
    st.subheader("🏭 C. Onshore Structural Engineering")
    st.write("Pipe rack project scoping and shared structural modelling, loading, connection and FEM workflows.")
    st.page_link("pages/11_Onshore_Pipe_Rack_Engineering.py", label="Onshore Pipe Rack Engineering", icon="🏭", use_container_width=True)
    st.markdown("**Workflow:** rack grid & elevations · columns/beams/bracing · member profiles/materials · pipe-support reactions · wind/seismic/operating/hydrotest loads · FEM review.")
    st.caption("Pipe flexibility/stress and piping-code checks are not provided by the current frame FEM.")

st.divider()
st.subheader("Shared project management & reporting")
metrics = st.columns(4)
metrics[0].metric("Project setup", "Common")
metrics[1].metric("Engineering domains", "3")
metrics[2].metric("Calculation engines", "Domain-specific")
metrics[3].metric("Design authorization", "Not provided")
st.page_link("pages/3_Project_Setup.py", label="Open Project Setup · Shared Input Register", icon="📁", use_container_width=True)
st.markdown("**Shared governance:** project metadata, design-basis references, input maturity, units and assumptions register, traceability, validation evidence, calculation exports and human review. Each solver retains its governing equations, boundary conditions and verification requirements.")
st.warning("Do not treat nominal material values, demonstration geometry, assumed environmental conditions or preliminary screening ratios as approved project inputs. API RP 2A and AISC numerical code checks remain gated until applicable licensed clauses, implementation and independent verification are complete.")
st.caption("Development branch: audit/engineering-hardening. Not merged into main. Streamlit Cloud deployment must be verified separately.")
