"""Registry and integration status for preserved Ocean Intella installation engines."""
import streamlit as st

st.set_page_config(page_title="Installation Engineering Hub", page_icon="⚓", layout="wide")
st.title("⚓ B. Offshore Installation Engineering")
st.caption("ORIGINAL OCEAN INTELLA ENGINE REGISTRY · PRESERVE FIRST · INTEGRATE WITH EVIDENCE")

st.info("This page is an integration registry, not a claim that every legacy notebook is already an interactive or validated application. Original solver assets remain separate until their inputs, outputs and numerical assumptions have been reviewed.")

st.subheader("Current integration workspaces")
st.page_link("pages/12_Robotic_Pipelay_And_Optimization.py", label="Robotic S-lay/J-lay & Pipelay Optimization — Source Audit", icon="🤖", use_container_width=True)
st.page_link("pages/2_Quacking_Dolphin_Pipelay_Assistant.py", label="Quacking Dolphin — Static Pipelay Assistant", icon="🐬", use_container_width=True)
st.page_link("pages/5_Pipe_Properties_And_Stinger_Geometry.py", label="Pipe Properties & Stinger Geometry", icon="🧰", use_container_width=True)

st.subheader("Original engine inventory")
items = [
    ("Robotic S-lay v8a dynamic model", "ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb", "Source map and in-memory adapter implemented. Long-running execution and dynamic regression/sensitivity validation remain pending."),
    ("Robotic S-lay v8b with stinger", "ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb", "Source map completed; execution blocked because tau_stinger is not assembled into static_func/dynamic_func."),
    ("J-lay", "ocean_intella/robotic_pipe/ inspected directory", "J-lay-specific solver not identified; source mapping required. No S-lay relabelling."),
    ("Static pipelay", "ocean_intella/pipelay_profile_optimization/static_pipelay.py", "Legacy solver preserved; validated input adapter and project-linked workflow exist; physical validation remains."),
    ("Genetic-algorithm optimization", "ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py", "Legacy source preserved; project-scoped DEAP adapter now records inputs, bounds, objective, constraints, run ID and PDF/JSON reports."),
    ("Riser installation", "Original capability in project scope", "Source-to-workflow mapping and validation required."),
    ("Umbilical installation", "Original capability in project scope", "Source-to-workflow mapping and validation required."),
    ("Davit / single-vessel / tandem lifting", "engineering_validation/reviewed_notebooks/", "Reviewed notebook assets preserved; interactive workflow integration pending."),
    ("OTEC pipe", "ocean_intella/OTEC_pipe/", "Legacy notebook preserved; interactive workflow integration pending."),
    ("PDE pipe (6-DOF)", "ocean_intella/PDE_pipe/", "Legacy notebook preserved; numerical audit issues remain open."),
    ("Initiation / abandonment / recovery", "Original installation research scope", "Source-to-workflow mapping and validation required."),
]
for name, source, status in items:
    with st.expander(name):
        st.write(f"**Source / location:** {source}")
        st.warning(status)

st.subheader("Integration gates")
st.markdown(
    "1. Identify the exact original solver and preserve its source/version.\n"
    "2. Document input units, sign conventions, boundary conditions, time integration and outputs.\n"
    "3. Build a controlled adapter without rewriting inherited solver equations.\n"
    "4. Add independent analytical/benchmark cases and regression tests.\n"
    "5. Add a Streamlit workflow with explicit input maturity and traceable exports.\n"
    "6. Keep results REVIEW REQUIRED until independent engineering approval."
)
st.warning("A notebook existing in the repository does not establish design validity. Do not use unverified legacy outputs for project design or offshore operations.")
