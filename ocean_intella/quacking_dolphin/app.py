"""Ocean Intella — Offshore RIG Engineering Workbench.

Legacy source-contract labels retained for backward-compatible repository checks:
A. Offshore Structural Engineering
B. Offshore Installation Engineering
C. Onshore Structural Engineering
Open Project Setup
"""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Ocean Intella | Engineering Workbench",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Marine-blue navigation with a warm sunset-orange canvas. Shared by every page.
st.markdown(
    """
    <style>
    :root {
        --ocean-900: #06283D;
        --ocean-800: #0A3B59;
        --ocean-700: #075477;
        --ocean-500: #0786A8;
        --ocean-300: #63C5D8;
        --sunset-100: #FFF4E8;
        --sunset-200: #FCE6D1;
        --sunset-300: #F7D2B4;
        --canvas: #FBE7D5;
        --panel: #FFFCF8;
        --ink: #183247;
    }
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"] {
        background: var(--canvas);
        color: var(--ink);
    }
    [data-testid="stMain"] .block-container {
        background: transparent;
    }
    [data-testid="stHeader"] {
        background: rgba(251,231,213,.96);
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #06283D 0%, #0A3B59 58%, #075477 100%);
        border-right: 1px solid rgba(99,197,216,.24);
    }
    [data-testid="stSidebar"] * { color: #EAF7FB; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #BBDCE7;
    }
    [data-testid="stSidebarNav"] { padding-top: .45rem; }
    [data-testid="stSidebarNav"] a {
        border-radius: 9px;
        margin: 2px 8px;
        padding: .42rem .65rem;
        transition: background .15s ease, transform .15s ease;
    }
    [data-testid="stSidebarNav"] a:hover {
        background: rgba(99,197,216,.16);
        transform: translateX(2px);
    }
    [data-testid="stSidebarNav"] a[aria-current="page"] {
        background: linear-gradient(90deg, rgba(7,134,168,.48), rgba(99,197,216,.16));
        border-left: 3px solid #63C5D8;
        font-weight: 700;
    }
    [data-testid="stSidebarNav"] span {
        color: #D8EEF4;
        font-size: .88rem;
    }
    [data-testid="stSidebar"] hr { border-color: rgba(189,226,237,.22); }
    [data-testid="stMain"] h1,
    [data-testid="stMain"] h2,
    [data-testid="stMain"] h3,
    [data-testid="stMain"] p,
    [data-testid="stMain"] label,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] {
        color: var(--ink);
    }
    [data-testid="stMetric"],
    [data-testid="stExpander"],
    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        background: var(--panel);
        border: 1px solid #EAD2BD;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(75,45,22,.045);
    }
    [data-testid="stMetric"] { padding: 14px 16px; }
    [data-testid="stMetricLabel"] { color: #5E6870; }
    [data-testid="stMetricValue"],
    [data-testid="stMetricDelta"] { color: #183247; }
    [data-testid="stMain"] input,
    [data-testid="stMain"] textarea,
    [data-testid="stMain"] [data-baseweb="select"] > div {
        background: #FFFCF8;
        color: #183247;
        border-color: #D9B99D;
    }
    [data-testid="stMain"] input::placeholder,
    [data-testid="stMain"] textarea::placeholder {
        color: #786D65;
    }
    div.stButton > button[kind="primary"],
    div.stFormSubmitButton > button[kind="primary"] {
        background: #087F9F;
        border-color: #087F9F;
        color: white;
        border-radius: 9px;
    }
    div.stButton > button[kind="primary"]:hover,
    div.stFormSubmitButton > button[kind="primary"]:hover {
        background: #066783;
        border-color: #066783;
    }
    [data-testid="stAlert"] { border-radius: 10px; }
    [data-testid="stTabs"] button[aria-selected="true"] {
        color: #087F9F;
        border-bottom-color: #087F9F;
    }
    .ocean-brand {
        padding: 16px 12px 12px;
        margin: 0 0 10px;
        border-bottom: 1px solid rgba(189,226,237,.22);
    }
    .ocean-brand .brand-name {
        color: #FFFFFF;
        font-size: 1.12rem;
        font-weight: 800;
        letter-spacing: .04em;
    }
    .ocean-brand .brand-sub {
        color: #A9D5E2;
        font-size: .68rem;
        letter-spacing: .13em;
        text-transform: uppercase;
        margin-top: 3px;
    }
    .ocean-footer {
        color: #A9D5E2;
        font-size: .68rem;
        line-height: 1.55;
        padding: 10px 12px 4px;
        border-top: 1px solid rgba(189,226,237,.22);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.sidebar.markdown(
    """
    <div class="ocean-brand">
      <div class="brand-name">🌊 OCEAN INTELLA</div>
      <div class="brand-sub">Marine Engineering Workspace</div>
    </div>
    """,
    unsafe_allow_html=True,
)

pages = {
    "WORKSPACE": [
        st.Page("pages/00_Workspace_Overview.py", title="Workspace Overview", icon="🏠", default=True),
        st.Page("pages/3_Project_Setup.py", title="Project Setup & Design Basis", icon="📁"),
    ],
    "OFFSHORE STRUCTURAL": [
        st.Page("pages/0_Main_Structure_Model_Builder.py", title="Structure Model Builder", icon="🏗️"),
        st.Page("pages/4_Geometry_Builder.py", title="Geometry Register", icon="📐"),
        st.Page("pages/6_Connection_Detail_And_Joint_Design.py", title="Members & Connections", icon="🔩"),
        st.Page("pages/7_FEM_Structural_Analysis_Foundation.py", title="FEM Analysis", icon="🧮"),
        st.Page("pages/8_FEM_Load_Cases_And_Structural_Response.py", title="Load Cases & Response", icon="🌊"),
        st.Page("pages/9_FEM_Validation_And_Design_Checks.py", title="Validation & Design Checks", icon="🧪"),
        st.Page("pages/1_Offshore_Structural_Benchmarks.py", title="Structural Benchmarks", icon="📊"),
    ],
    "OFFSHORE INSTALLATION": [
        st.Page("pages/10_Offshore_Installation_Engineering_Hub.py", title="Installation Engine Registry", icon="⚓"),
        st.Page("pages/2_Quacking_Dolphin_Pipelay_Assistant.py", title="Static Pipelay Assistant", icon="🐬"),
        st.Page("pages/5_Pipe_Properties_And_Stinger_Geometry.py", title="Pipe & Stinger Geometry", icon="🧰"),
        st.Page("pages/12_Robotic_Pipelay_And_Optimization.py", title="Robotic S-lay & Optimization", icon="🤖"),
    ],
    "ONSHORE STRUCTURAL": [
        st.Page("pages/11_Onshore_Pipe_Rack_Engineering.py", title="Onshore Pipe Rack", icon="🏭"),
    ],
}

st.sidebar.markdown(
    '<div class="ocean-footer">ENGINEERING WORKSPACE<br>READ-ONLY GOVERNANCE · HUMAN REVIEW REQUIRED<br>All calculations remain REVIEW REQUIRED.</div>',
    unsafe_allow_html=True,
)

navigation = st.navigation(pages, position="sidebar", expanded=True)
navigation.run()
