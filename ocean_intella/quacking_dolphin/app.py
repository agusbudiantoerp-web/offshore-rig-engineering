"""Integrated Ocean Intella workspace for offshore structural and installation engineering."""

import streamlit as st

st.set_page_config(
    page_title="Ocean Intella | Offshore Engineering",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🌊 Ocean Intella — Offshore Engineering Workbench")
st.caption("ONE PLATFORM · TWO ENGINEERING DOMAINS · SHARED PROJECT GOVERNANCE")
st.info(
    "Development and research workspace. Demonstration models and preliminary "
    "calculations are not design approval or operational authorization. "
    "All engineering outputs require independent qualified review."
)

st.markdown(
    "Ocean Intella brings the new structural engineering workspace and the "
    "repository's established offshore installation engines together under "
    "one project environment. Existing solvers remain separate and are "
    "integrated progressively; opening this hub does not execute a solver."
)

structural, installation = st.columns(2, gap="large")

with structural:
    st.subheader("🏗️ A. Offshore Structural Engineering")
    st.write(
        "Create, assign, analyse and review offshore structures using one "
        "canonical geometry and FEM handoff."
    )
    st.page_link(
        "pages/0_Main_Structure_Model_Builder.py",
        label="1 · Manual CAD & Structure Templates",
        icon="🏗️",
        use_container_width=True,
    )
    st.page_link(
        "pages/4_Geometry_Builder.py",
        label="2 · Geometry Register",
        icon="📐",
        use_container_width=True,
    )
    st.page_link(
        "pages/6_Connection_Detail_And_Joint_Design.py",
        label="3 · Member, Joint & Connection Design",
        icon="🔩",
        use_container_width=True,
    )
    st.page_link(
        "pages/7_FEM_Structural_Analysis_Foundation.py",
        label="4 · FEM Structural Analysis",
        icon="🧮",
        use_container_width=True,
    )
    st.page_link(
        "pages/8_FEM_Load_Cases_And_Structural_Response.py",
        label="5 · Loads & Structural Response",
        icon="🌊",
        use_container_width=True,
    )
    st.page_link(
        "pages/9_FEM_Validation_And_Design_Checks.py",
        label="6 · Validation & Design Checks",
        icon="🧪",
        use_container_width=True,
    )
    st.page_link(
        "pages/1_Offshore_Structural_Benchmarks.py",
        label="7 · Offshore Structural Benchmarks",
        icon="📊",
        use_container_width=True,
    )

with installation:
    st.subheader("⚓ B. Offshore Installation Engineering")
    st.write(
        "Preserve Ocean Intella's original installation engines and expose "
        "them through a common project workflow without replacing their "
        "underlying numerical models."
    )
    st.page_link(
        "pages/2_Quacking_Dolphin_Pipelay_Assistant.py",
        label="1 · Pipelay Assistant",
        icon="🐬",
        use_container_width=True,
    )
    st.page_link(
        "pages/5_Pipe_Properties_And_Stinger_Geometry.py",
        label="2 · Pipe Properties & Stinger Geometry",
        icon="🧰",
        use_container_width=True,
    )
    st.page_link(
        "pages/10_Offshore_Installation_Engineering_Hub.py",
        label="3 · Legacy Installation Engine Registry",
        icon="🗂️",
        use_container_width=True,
    )
    st.markdown("**Preserved engine families**")
    st.markdown(
        "- Pipelay and robotic S-lay/J-lay\n"
        "- Riser and umbilical installation\n"
        "- Davit, single-vessel and tandem lifting\n"
        "- OTEC and PDE pipe models\n"
        "- Pipelay initiation, abandonment and recovery\n"
        "- Genetic-algorithm pipelay profile optimization"
    )
    st.caption(
        "The registry identifies original engine assets and integration "
        "readiness. A preserved notebook is not yet a production-ready "
        "interactive application module."
    )

st.divider()
st.subheader("Shared project workflow")
workflow = st.columns(4)
workflow[0].metric("Project setup", "Common")
workflow[1].metric("Engineering domains", "2")
workflow[2].metric("Solver execution", "Module-specific")
workflow[3].metric("Design authorization", "Not provided")

st.page_link(
    "pages/3_Project_Setup.py",
    label="Open Shared Project Setup & Input Register",
    icon="📁",
    use_container_width=True,
)

st.markdown(
    "**Common governance:** project metadata, design-basis references, "
    "input maturity, traceability, validation evidence and human review. "
    "Structural and installation solvers retain their own units, assumptions, "
    "boundary conditions and verification requirements."
)
st.warning(
    "Do not treat nominal material values, demonstration geometry, assumed "
    "environmental conditions or preliminary screening ratios as approved "
    "project inputs. API RP 2A and AISC numerical code checks remain gated "
    "until the applicable licensed clauses, implementation and independent "
    "verification are complete."
)
st.caption(
    "Development branch: audit/engineering-hardening. This workspace has "
    "not been merged into main and deployment on Streamlit Cloud must be "
    "verified separately."
)
