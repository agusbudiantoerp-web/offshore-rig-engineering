"""Onshore pipe-rack engineering workspace entry point.

This page routes pipe-rack projects into the shared canonical geometry/FEM
workflow. It does not introduce a separate solver or claim code compliance.
"""
import streamlit as st

st.set_page_config(page_title="Onshore Pipe Rack Engineering", page_icon="🏭", layout="wide")
st.title("🏭 C. Onshore Structural Engineering")
st.caption("PIPE RACK · SHARED PROJECT MODEL · COMMON FEM AND REPORTING WORKFLOW")

st.info(
    "Pipe-rack models use the shared structure geometry and FEM workflow. "
    "This entry point provides project scoping and routes to the existing "
    "canonical model builder; it does not execute a separate pipe-stress "
    "or piping-code solver."
)

st.subheader("Pipe-rack project definition")
c1, c2, c3 = st.columns(3)
with c1:
    st.selectbox("Rack arrangement", ["Single-tier", "Multi-tier", "Portal frame", "Modular / multi-bay"], key="rack_arrangement")
with c2:
    st.selectbox("Primary framing", ["Transverse portal frames", "Longitudinal braced frames", "Moment frame", "Mixed braced / moment frame"], key="rack_framing")
with c3:
    st.selectbox("Support concept", ["Column base plate", "RC pedestal", "Pile-supported", "Existing structure interface"], key="rack_support")

st.markdown("### Recommended modelling sequence")
st.markdown(
    "1. Define rack grid lines, bay spacing, elevations and expansion gaps.\n"
    "2. Create columns, transverse beams, longitudinal beams and bracing in the shared 3D model builder.\n"
    "3. Assign PIPE or BOX/RHS/SHS member sections and project material data.\n"
    "4. Define support restraints and project-specific load cases in the FEM workflow.\n"
    "5. Review member actions, preliminary stresses, equilibrium and mesh/station sensitivity.\n"
    "6. Record connection design basis, calculation assumptions and independent review."
)

st.subheader("Open shared engineering modules")
st.page_link("pages/0_Main_Structure_Model_Builder.py", label="1 · Pipe Rack Geometry & Member Modelling", icon="📐", use_container_width=True)
st.page_link("pages/8_FEM_Load_Cases_And_Structural_Response.py", label="2 · Load Cases & Structural Response", icon="🧮", use_container_width=True)
st.page_link("pages/6_Connection_Detail_And_Joint_Design.py", label="3 · Connection Detail & Preliminary Screening", icon="🔩", use_container_width=True)
st.page_link("pages/9_FEM_Validation_And_Design_Checks.py", label="4 · FEM Validation & Design Checks", icon="🧪", use_container_width=True)
st.page_link("pages/3_Project_Setup.py", label="5 · Shared Project Setup & Input Register", icon="📁", use_container_width=True)

st.subheader("Pipe-rack load register — engineering inputs to be established")
st.markdown(
    "- Structural self-weight and permanent attachments.\n"
    "- Pipe operating, empty, hydrotest and maintenance loads.\n"
    "- Thermal anchor, guide, friction and occasional piping reactions supplied by piping stress analysis.\n"
    "- Wind, seismic, rain/ponding where relevant, and project-defined accidental loads.\n"
    "- Cable trays, equipment, platforms, ladders and access loads."
)
st.warning(
    "Piping flexibility/stress analysis, nozzle loads, thermal expansion, "
    "pipe support design, fire/blast assessment and jurisdiction-specific "
    "building-code combinations are not automatically solved by this "
    "structural frame workflow. Import/reconcile verified reactions and "
    "load combinations before design use."
)
st.error(
    "STATUS: REVIEW REQUIRED. Preliminary frame FEM and screening outputs "
    "are not a certified pipe-rack design or construction release. Confirm "
    "the governing project codes/editions, geotechnical/support data, "
    "load combinations, connection details and independent engineering review."
)
