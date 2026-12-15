"""Main structure model builder; canonical source for downstream geometry and FEM."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engineering_validation.geometry.main_structure_model import (
    build_manual_grid, build_template, to_legacy_geometry,
)
from engineering_validation.geometry.geometry_register import validate_geometry

st.set_page_config(page_title="Main Structure Model Builder", page_icon="🏗️", layout="wide")
st.title("Main Structure Model Builder")
st.caption("CANONICAL STRUCTURE GEOMETRY · TEMPLATE OR MANUAL GRID · FEM-READY DATA CONTRACT")

st.info(
    "Model ini adalah sumber geometri utama. Joint ID, member ID, koordinat global, "
    "profil penampang, dan konektivitas disimpan dalam format yang dapat dibaca Geometry Builder lama."
)

mode = st.radio("Modeling mode", ["Template structure", "Manual grid"], horizontal=True, key="main_model_mode")
shape = st.selectbox("Main member section", ["PIPE", "BOX / RHS / SHS"], key="main_model_shape")
profile_cols = st.columns(4)
with profile_cols[0]:
    material = st.selectbox("Material grade", ["S355", "S275", "S460", "ASTM A36", "ASTM A572 Gr.50", "Other / user-defined"], key="main_model_material")
with profile_cols[1]:
    if shape == "PIPE":
        diameter = st.number_input("Outside diameter (m)", min_value=0.02, max_value=5.0, value=1.20, step=0.05, key="main_pipe_d")
    else:
        width = st.number_input("Outer width B (m)", min_value=0.02, max_value=5.0, value=0.60, step=0.05, key="main_box_b")
with profile_cols[2]:
    if shape == "PIPE":
        wall = st.number_input("Wall thickness (m)", min_value=0.001, max_value=1.0, value=0.040, step=0.005, key="main_pipe_t")
    else:
        depth = st.number_input("Outer depth H (m)", min_value=0.02, max_value=5.0, value=0.60, step=0.05, key="main_box_h")
with profile_cols[3]:
    if shape == "PIPE":
        st.metric("Section", f"CHS Ø{diameter:.3f} m")
    else:
        wall = st.number_input("Wall thickness (m)", min_value=0.001, max_value=1.0, value=0.025, step=0.005, key="main_box_t")
        st.metric("Section", f"RHS {width:.3f} × {depth:.3f} m")
profile = {"section_shape": "PIPE" if shape == "PIPE" else "BOX",
           "material": material, "wall_thickness_m": float(wall)}
if shape == "PIPE":
    profile["outer_diameter_m"] = float(diameter)
else:
    profile.update({"section_width_m": float(width), "section_depth_m": float(depth)})

if mode == "Template structure":
    template = st.selectbox("Structure template", [
        "Fixed jacket (4-leg)", "Fixed jacket (6-leg)", "Portal frame", "Pipe rack"
    ])
    c1, c2, c3 = st.columns(3)
    with c1:
        span_x = st.number_input("Bay spacing X (m)", min_value=1.0, max_value=100.0, value=12.0, step=1.0)
    with c2:
        span_y = st.number_input("Bay spacing Y (m)", min_value=1.0, max_value=100.0, value=12.0, step=1.0)
    with c3:
        height = st.number_input("Total height (m)", min_value=1.0, max_value=200.0, value=24.0, step=1.0)
    bays = st.number_input("Vertical bays", min_value=1, max_value=20, value=3, step=1)
    if st.button("Generate template model", type="primary"):
        joints, members = build_template(template, span_x, span_y, height, int(bays), profile)
        st.session_state["main_structure_joints"] = pd.DataFrame(joints)
        st.session_state["main_structure_members"] = pd.DataFrame(members)
        st.session_state["main_structure_model_source"] = f"TEMPLATE: {template}"
else:
    st.markdown("Enter spacing values separated by commas. Example: `12, 12, 15`.")
    c1, c2, c3 = st.columns(3)
    with c1:
        x_text = st.text_input("X bay spacings (m)", "12, 12")
    with c2:
        y_text = st.text_input("Y bay spacings (m)", "12")
    with c3:
        z_text = st.text_input("Level elevations Z (m)", "0, 8, 16, 24")
    braces = st.checkbox("Generate diagonal braces in each 3D grid cell", value=True)
    if st.button("Generate manual grid", type="primary"):
        try:
            parse = lambda value: [float(v.strip()) for v in value.split(",") if v.strip()]
            joints, members = build_manual_grid(parse(x_text), parse(y_text), parse(z_text), profile, braces)
            st.session_state["main_structure_joints"] = pd.DataFrame(joints)
            st.session_state["main_structure_members"] = pd.DataFrame(members)
            st.session_state["main_structure_model_source"] = "MANUAL CARTESIAN GRID"
        except Exception as exc:
            st.error(f"Grid generation failed: {exc}")

joints_df = st.session_state.get("main_structure_joints")
members_df = st.session_state.get("main_structure_members")
if joints_df is not None and members_df is not None:
    st.divider()
    st.subheader("Edit generated structure")
    st.caption("Joint and member tables remain editable. Keep IDs unique and ensure every member references two existing joints.")
    joints_df = st.data_editor(joints_df, num_rows="dynamic", use_container_width=True, key="main_structure_joint_editor")
    members_df = st.data_editor(members_df, num_rows="dynamic", use_container_width=True, key="main_structure_member_editor")
    st.session_state["main_structure_joints"] = joints_df
    st.session_state["main_structure_members"] = members_df

    legacy_joints, legacy_members = to_legacy_geometry(joints_df.to_dict("records"), members_df.to_dict("records"))
    report = validate_geometry(legacy_joints, legacy_members)
    c1, c2, c3 = st.columns(3)
    c1.metric("Joints", report["joint_count"])
    c2.metric("Members", report["member_count"])
    c3.metric("Geometry integrity", "PASS" if report["valid"] else "REVIEW")
    if report["valid"]:
        st.success("Joint IDs, member connectivity, coordinates and section dimensions passed input-integrity screening.")
    else:
        st.warning("Geometry needs correction before downstream use.")
        for issue in report["issues"]:
            st.write(f"- {issue}")

    node_map = {str(r["joint_id"]): r for r in legacy_joints}
    fig = go.Figure()
    for member in legacy_members:
        a, b = node_map.get(str(member.get("start_joint"))), node_map.get(str(member.get("end_joint")))
        if a is None or b is None:
            continue
        fig.add_trace(go.Scatter3d(x=[a["x_m"], b["x_m"]], y=[a["y_m"], b["y_m"]],
            z=[a["z_m"], b["z_m"]], mode="lines", line={"width": 5},
            name=str(member.get("member_type", "MEMBER")), showlegend=False,
            hovertemplate=f'{member["member_id"]}<extra></extra>'))
    if legacy_joints:
        fig.add_trace(go.Scatter3d(x=[r["x_m"] for r in legacy_joints],
            y=[r["y_m"] for r in legacy_joints], z=[r["z_m"] for r in legacy_joints],
            mode="markers+text", text=[r["joint_id"] for r in legacy_joints],
            textposition="top center", marker={"size": 4}, name="Joints"))
    fig.update_layout(height=650, scene={"xaxis_title":"X (m)", "yaxis_title":"Y (m)",
        "zaxis_title":"Z (m)", "aspectmode":"data"}, margin={"l":0,"r":0,"t":10,"b":0})
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f'Model source: {st.session_state.get("main_structure_model_source", "USER MODEL")}')
    st.warning("This is a geometry/connectivity preview, not a finite-element solution. No stiffness, stress, buckling, fatigue or code resistance is calculated in this phase.")
    if st.button("Publish model to legacy Geometry Builder session", type="primary"):
        st.session_state["geometry_joints"] = pd.DataFrame(legacy_joints)
        st.session_state["geometry_members"] = pd.DataFrame(legacy_members)
        st.session_state["geometry_validation_report"] = report
        st.success("Shared geometry_joints and geometry_members are now populated for Geometry Builder.")
    payload = {
        "schema_version": "2.0", "record_type": "main_structure_model",
        "model_source": st.session_state.get("main_structure_model_source"),
        "joints": legacy_joints, "members": legacy_members,
        "geometry_validation": report,
        "fem_handoff": {"node_identity": "joint_id", "member_connectivity": ["start_joint", "end_joint"],
                        "coordinate_system": "global Cartesian metres", "status": "GEOMETRY_ONLY_NOT_SOLVED"},
        "engineering_status": "REVIEW REQUIRED",
    }
    st.download_button("Export canonical model JSON", json.dumps(payload, indent=2, default=str).encode(),
                       "main_structure_model.json", "application/json")
