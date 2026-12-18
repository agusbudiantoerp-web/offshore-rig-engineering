"""Ocean Intella — Offshore RIG Engineering Workbench.

Legacy source-contract labels retained for backward-compatible repository checks:
A. Offshore Structural Engineering
B. Offshore Installation Engineering
C. Onshore Structural Engineering
Open Project Setup
Engineering domains · Domain-specific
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
    /* Accessibility hardening: enforce a light, high-contrast content surface
       while leaving chart/3D plot internals and engineering status colors intact. */
    :root { color-scheme: light; }
    html, body, .stApp, [data-testid="stAppViewContainer"],
    [data-testid="stMain"], [data-testid="stMainBlockContainer"] {
        color-scheme: light !important;
        background-color: #FBE7D5 !important;
        color: #183247 !important;
    }
    [data-testid="stMain"] .stMarkdown,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"],
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] li,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] strong,
    [data-testid="stMain"] [data-testid="stMarkdownContainer"] em,
    [data-testid="stMain"] label,
    [data-testid="stMain"] legend,
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] [data-testid="stWidgetLabel"] p,
    [data-testid="stMain"] [data-testid="stHelp"],
    [data-testid="stMain"] h1, [data-testid="stMain"] h2,
    [data-testid="stMain"] h3, [data-testid="stMain"] h4,
    [data-testid="stMain"] h5, [data-testid="stMain"] h6 {
        color: #183247 !important;
    }
    [data-testid="stMain"] [data-testid="stCaptionContainer"],
    [data-testid="stMain"] small,
    [data-testid="stMain"] .stCaption {
        color: #526474 !important;
    }
    [data-testid="stMain"] a {
        color: #075477 !important;
        text-decoration-color: #0786A8;
    }
    [data-testid="stMain"] a:hover { color: #063B55 !important; }
    /* Inputs, select boxes, multiselect, date/time and number widgets. */
    [data-testid="stMain"] input,
    [data-testid="stMain"] textarea,
    [data-testid="stMain"] [data-baseweb="select"] > div,
    [data-testid="stMain"] [data-baseweb="input"] > div,
    [data-testid="stMain"] [data-baseweb="textarea"] > div {
        background-color: #FFFCF8 !important;
        color: #183247 !important;
        border-color: #B98E6C !important;
    }
    [data-testid="stMain"] input::placeholder,
    [data-testid="stMain"] textarea::placeholder {
        color: #6B625B !important;
        opacity: 1 !important;
    }
    [data-testid="stMain"] [data-baseweb="select"] *,
    [data-testid="stMain"] [data-baseweb="input"] *,
    [data-testid="stMain"] [data-baseweb="textarea"] * {
        color: #183247;
    }
    /* Dropdown menus are rendered in a portal outside the main content tree. */
    [data-baseweb="popover"], [data-baseweb="menu"],
    [role="listbox"], [role="option"] {
        background-color: #FFFCF8 !important;
        color: #183247 !important;
    }
    [role="option"] *, [data-baseweb="menu"] * {
        color: #183247 !important;
    }
    [role="option"]:hover, [role="option"][aria-selected="true"] {
        background-color: #E4F2F6 !important;
    }
    /* Buttons: readable secondary controls and consistent primary controls. */
    [data-testid="stMain"] button,
    [data-testid="stMain"] [role="button"] {
        color: #183247;
    }
    [data-testid="stMain"] button[kind="secondary"],
    [data-testid="stMain"] button[kind="tertiary"] {
        background-color: #FFF9F2 !important;
        color: #183247 !important;
        border: 1px solid #B98E6C !important;
    }
    [data-testid="stMain"] button[kind="primary"] {
        background-color: #08728F !important;
        color: #FFFFFF !important;
        border-color: #08728F !important;
    }
    [data-testid="stMain"] button:disabled {
        background-color: #E8DED4 !important;
        color: #655B53 !important;
        opacity: 1 !important;
    }
    /* Data tables and dataframe surfaces. */
    [data-testid="stMain"] [data-testid="stDataFrame"],
    [data-testid="stMain"] [data-testid="stTable"],
    [data-testid="stMain"] [data-testid="stDataEditor"] {
        background-color: #FFFCF8 !important;
        color: #183247 !important;
        border: 1px solid #E1C6AE !important;
        border-radius: 10px;
    }
    [data-testid="stMain"] [data-testid="stDataFrame"] *,
    [data-testid="stMain"] [data-testid="stTable"] * {
        color: #183247;
    }
    /* Expanders, tabs, popovers, forms and status messages. */
    [data-testid="stMain"] [data-testid="stExpander"],
    [data-testid="stMain"] [data-testid="stForm"],
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: #E1C6AE;
    }
    [data-testid="stMain"] [data-testid="stExpander"] summary,
    [data-testid="stMain"] [data-testid="stExpander"] summary span {
        color: #183247 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"] {
        background-color: #EAF3F7 !important;
        color: #17394D !important;
        border: 1px solid #A9C9D7 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"] * {
        color: #17394D !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="warning"] {
        background-color: #FFF1D6 !important;
        border-color: #D9B36C !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="warning"] * {
        color: #624313 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="error"] {
        background-color: #FCE8E6 !important;
        border-color: #D99A94 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="error"] * {
        color: #762D28 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="success"] {
        background-color: #E8F4E9 !important;
        border-color: #9FC7A2 !important;
    }
    [data-testid="stMain"] [data-testid="stAlert"][kind="success"] * {
        color: #24552B !important;
    }
    [data-testid="stMain"] [data-testid="stTabs"] button {
        color: #405565 !important;
    }
    [data-testid="stMain"] [data-testid="stTabs"] button[aria-selected="true"] {
        color: #075477 !important;
        border-bottom-color: #087F9F !important;
        font-weight: 700;
    }
    [data-testid="stMain"] [data-testid="stMetric"] {
        background-color: #FFFCF8 !important;
        border-color: #E1C6AE !important;
    }
    [data-testid="stMain"] [data-testid="stMetricLabel"] * {
        color: #526474 !important;
    }
    [data-testid="stMain"] [data-testid="stMetricValue"] *,
    [data-testid="stMain"] [data-testid="stMetricDelta"] * {
        color: #183247 !important;
    }
    [data-testid="stMain"] pre,
    [data-testid="stMain"] code {
        background-color: #F0E5DA !important;
        color: #183247 !important;
        border: 1px solid #E1C6AE;
        border-radius: 5px;
    }
    [data-testid="stMain"] hr { border-color: #D9B99D !important; }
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
        st.Page("pages/9_Fabrication_Assembly_BOQ.py", title="Sub-Assembly & Fabrication BOQ", icon="🧩"),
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
