"""Main Streamlit workspace for Offshore RIG Engineering."""

import streamlit as st

st.set_page_config(page_title="Offshore RIG Engineering", page_icon="🌊",
                   layout="wide", initial_sidebar_state="expanded")
st.title("🌊 Offshore RIG Engineering Workbench")
st.caption("Ocean Intella · Integrated offshore engineering workspace")
st.info("Development workspace. Reference models and preliminary calculations are for engineering exploration only; they are not design approval or operational authorization.")
st.markdown("Engineering calculation modules remain separated from the user interface so they can be tested independently and expanded without rewriting the underlying solvers.")

st.subheader("Application modules")
left, right = st.columns(2)
with left:
    st.markdown("### 🏗️ Main Structure Model Builder")
    st.write("Build a structural model from templates or a manual Cartesian grid, assign pipe/box profiles, edit member connectivity, and hand off the same geometry to legacy Geometry Builder and future FEM.")
    st.page_link("pages/0_Main_Structure_Model_Builder.py", label="Open Main Structure Model Builder", icon="🏗️", use_container_width=True)
with right:
    st.markdown("### 🌐 Offshore Structural Benchmarks")
    st.write("Reference fixed-leg jacket and jack-up scenarios, Morison member loads, 3D tubular geometry, nodal load projection, and equilibrium diagnostics.")
    st.page_link("pages/1_Offshore_Structural_Benchmarks.py", label="Open Structural Benchmarks", icon="🌊", use_container_width=True)

st.markdown("### 🐬 Quacking Dolphin — Pipelay Assistant")
st.write("Natural-language interface for preliminary static pipelay analysis. Requires a Groq API key in Streamlit Secrets to enable the agent.")
st.page_link("pages/2_Quacking_Dolphin_Pipelay_Assistant.py", label="Open Pipelay Assistant", icon="🐬", use_container_width=True)
st.markdown("### 📁 Project Setup & Input Register")
st.write("Create a project metadata record, track design-basis document references, record input maturity, and export a traceability register as JSON.")
st.page_link("pages/3_Project_Setup.py", label="Open Project Setup", icon="📁", use_container_width=True)
st.markdown("### 📐 Geometry Builder")
st.write("Create joint coordinates and tubular/box member connectivity, validate geometry integrity, and export the register for controlled engineering review.")
st.page_link("pages/4_Geometry_Builder.py", label="Open Geometry Builder", icon="📐", use_container_width=True)
st.markdown("### 🌊 FEM Load Cases & Structural Response")
st.write("Apply dead, live, wind, equivalent-static seismic and regular-wave Morison loads to the canonical FEM model; recover member actions, elastic axial/bending stress and user-defined linear combinations.")
st.page_link("pages/8_FEM_Load_Cases_And_Structural_Response.py", label="Open FEM Load Cases & Structural Response", icon="🌊", use_container_width=True)

st.markdown("### 🧪 FEM Validation & Member Design Checks")
st.write("Analytical solver benchmark, global equilibrium audit, convergence evidence, preliminary AISC screening and code-basis validation gates.")
st.page_link("pages/9_FEM_Validation_And_Design_Checks.py", label="Open FEM Validation & Design Checks", icon="🧪", use_container_width=True)

st.markdown("### 🧮 FEM Structural Analysis Foundation")
st.write("Assemble 3D frame element stiffness, global stiffness matrix, boundary conditions and linear static displacement solution using the canonical assigned model.")
st.page_link("pages/7_FEM_Structural_Analysis_Foundation.py", label="Open FEM Structural Analysis Foundation", icon="🧮", use_container_width=True)

st.markdown("### 🔩 Connection Detail & Joint Design")
st.write("Bolted and fixed welded connection screening, dimensioned conceptual details, axial/shear/moment inputs, preliminary capacity ratios, and PDF calculation reports.")
st.page_link("pages/6_Connection_Detail_And_Joint_Design.py", label="Open Connection Detail & Joint Design", icon="🔩", use_container_width=True)

st.divider()
st.subheader("Development status")
status_cols = st.columns(3)
status_cols[0].metric("Workspace", "Streamlit")
status_cols[1].metric("Engineering scope", "Preliminary")
status_cols[2].metric("Order execution", "Not available")
st.warning("Default geometry, section thickness, wave conditions, coefficients, and other demonstration inputs must not be treated as project data. Replace them with approved inputs and obtain independent qualified engineering review before using results for design or offshore operations.")
st.markdown("Use the page navigation in the sidebar to switch between engineering modules. The structural solver and pipelay calculations are maintained as separate Python modules and are not executed merely by opening this home page.")
