"""Robotic S-lay/J-lay and pipelay optimization integration audit hub.

Legacy notebooks and solvers remain untouched. This page exposes source
traceability and audited integration status; it does not execute the dynamic
notebooks or the legacy genetic optimizer.
"""
import streamlit as st

st.set_page_config(page_title="Robotic Pipelay & Optimization", page_icon="🤖", layout="wide")
st.title("🤖 Robotic S-lay / J-lay & Pipelay Optimization")
st.caption("STAGE 1 · LEGACY SOLVER PRESERVATION · SOURCE AUDIT · CONTROLLED INTEGRATION")

st.info(
    "The original notebook and Python solver files are preserved. This first "
    "integration increment establishes source traceability and records "
    "implementation risks before any calculation engine is exposed as a "
    "production workflow."
)

st.subheader("Original S-lay dynamic model")
st.markdown(
    "- Two original notebooks are present: S-lay v8a and S-lay with stinger v8b.\n"
    "- The notebook describes a planar dynamic pipelay model with generalized "
    "coordinates and the motion equation M(q)q̈ + C(q,q̇)q̇ + H(q,q̇)q̇ + f(q) + g(q) = τ.\n"
    "- The visible setup includes a catenary initial profile, segmented pipe "
    "links, vessel inertia, hydrodynamic drag, bending stiffness and control inputs.\n"
    "- The notebooks contain fixed demonstration values (including water depth, "
    "pipe submerged weight, horizontal tension and vessel particulars); these "
    "must become explicit project inputs only after variable/units mapping."
)
c1, c2 = st.columns(2)
with c1:
    st.markdown("[Open original S-lay v8a notebook](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb)")
with c2:
    st.markdown("[Open original S-lay v8b with stinger](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb)")

st.warning(
    "J-lay-specific solver source was not identified in the inspected "
    "ocean_intella/robotic_pipe directory. J-lay is therefore marked SOURCE "
    "MAPPING REQUIRED, not implemented by relabelling the S-lay solver."
)

st.subheader("Original static pipelay and GA optimizer")
st.markdown(
    "- The inherited static solver is "
    "`ocean_intella/pipelay_profile_optimization/static_pipelay.py`.\n"
    "- The original DEAP optimizer is "
    "`pipelay_profile_ga_optimization.py`, with a separate elitism helper.\n"
    "- The optimizer currently embeds pipe and environmental data, search "
    "bounds, population/generation settings and stress-ratio penalty thresholds.\n"
    "- The legacy static solver's first output is numerically kN despite the "
    "historical variable name `Ttens_tonnef`; the existing guardrail adapter "
    "documents this distinction.\n"
    "- Existing input guardrails reject invalid geometry, non-positive "
    "submerged weight and singular tension/friction terms, but do not certify "
    "the inherited physical model."
)
st.markdown(
    "[Open original GA optimizer](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py) · "
    "[Open inherited static solver](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/ocean_intella/pipelay_profile_optimization/static_pipelay.py) · "
    "[Open input guardrails](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/blob/audit/engineering-hardening/engineering_validation/pipelay_guardrails.py)"
)

st.subheader("Integration status")
rows = [
    ("S-lay v8a dynamic notebook", "SOURCE LOCATED", "Variable, units, initial conditions, solver flow and output audit required."),
    ("S-lay v8b with stinger", "SOURCE LOCATED", "Differences from v8a and stinger geometry/constraints audit required."),
    ("J-lay", "SOURCE MAPPING REQUIRED", "No J-lay solver identified in inspected robotic_pipe folder."),
    ("Static pipelay solver", "ADAPTER EXISTS", "Existing preflight adapter and tests; physical model validation remains open."),
    ("GA pipelay optimization", "LEGACY SOURCE LOCATED", "Hard-coded inputs/bounds and penalty fitness require controlled adapter and independent objective review."),
]
for name, status, detail in rows:
    with st.expander(name, expanded=True):
        st.write(f"**Status:** {status}")
        st.write(detail)

st.subheader("Required integration sequence")
st.markdown(
    "1. Extract a source-to-variable map for each notebook without changing cells.\n"
    "2. Record SI/unit conventions, coordinate/sign conventions, boundary "
    "conditions, time integration, convergence criteria and output definitions.\n"
    "3. Create a read-only notebook regression fixture from known baseline "
    "inputs/outputs, including solver version and dependency versions.\n"
    "4. Build isolated adapters that call the preserved solver; no equation "
    "rewrite or hidden parameter substitution.\n"
    "5. Validate static equilibrium/catenary limits and dynamic time-step, "
    "mesh/node-count and energy/residual sensitivity independently.\n"
    "6. Integrate project inputs, run metadata and reports through the shared "
    "project governance layer."
)

st.error(
    "CURRENT STATUS: REVIEW REQUIRED · NOT FOR DESIGN OR OFFSHORE OPERATIONS. "
    "This page is a source-audit and integration-control milestone, not a "
    "validated robotic pipelay simulator. No dynamic notebook or GA run is "
    "executed from this page."
)
