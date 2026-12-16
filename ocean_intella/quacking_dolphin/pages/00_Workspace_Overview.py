"""Workspace overview and navigation landing page."""
import streamlit as st

st.title("🌊 Ocean Intella")
st.caption("INTEGRATED MARINE & OFFSHORE ENGINEERING WORKSPACE")
st.markdown(
    "A unified workspace for project setup, offshore structural engineering, "
    "offshore installation engineering and onshore structural engineering."
)

st.info(
    "Development and research environment. Demonstration models and preliminary "
    "calculations are not design approval or operational authorization. "
    "All engineering outputs require independent qualified review."
)

st.subheader("Engineering domains")
a, b, c = st.columns(3, gap="large")
with a:
    with st.container(border=True):
        st.markdown("### 🏗️ Offshore Structural")
        st.write("Structure modelling, geometry, member and connection design, FEM response, validation and benchmarks.")
        st.page_link("pages/0_Main_Structure_Model_Builder.py", label="Open Structure Model Builder", icon="🏗️", use_container_width=True)
with b:
    with st.container(border=True):
        st.markdown("### ⚓ Offshore Installation")
        st.write("Pipelay, S-lay research, stinger geometry, installation engine registry and optimization.")
        st.page_link("pages/10_Offshore_Installation_Engineering_Hub.py", label="Open Installation Hub", icon="⚓", use_container_width=True)
with c:
    with st.container(border=True):
        st.markdown("### 🏭 Onshore Structural")
        st.write("Pipe rack project scoping, structural modelling, loading and FEM review.")
        st.page_link("pages/11_Onshore_Pipe_Rack_Engineering.py", label="Open Pipe Rack Workspace", icon="🏭", use_container_width=True)

st.divider()
st.subheader("Recommended engineering workflow")
steps = st.columns(4)
for col, number, heading, detail in [
    (steps[0], "01", "Project setup", "Project metadata, revision, design basis and input maturity."),
    (steps[1], "02", "Build model", "Geometry, sections, materials, members and connections."),
    (steps[2], "03", "Analyse", "Load cases, solver execution and response review."),
    (steps[3], "04", "Validate & report", "Benchmarks, traceability, calculation records and human review."),
]:
    with col:
        with st.container(border=True):
            st.markdown(f"**{number} · {heading}**")
            st.caption(detail)

st.page_link("pages/3_Project_Setup.py", label="Start with Project Setup", icon="📁", use_container_width=True)

st.divider()
st.subheader("Platform governance")
metrics = st.columns(4)
metrics[0].metric("Engineering domains", "03")
metrics[1].metric("Calculation architecture", "Domain-specific")
metrics[2].metric("Design authorization", "Not provided")
metrics[3].metric("Output status", "REVIEW REQUIRED")
st.warning(
    "Do not treat nominal material values, demonstration geometry, assumed environmental "
    "conditions or preliminary screening ratios as approved project inputs. API RP 2A and "
    "AISC numerical code checks remain gated until applicable licensed clauses, implementation "
    "and independent verification are complete."
)
st.caption("Branch: audit/engineering-hardening · Changes are not merged into main.")
