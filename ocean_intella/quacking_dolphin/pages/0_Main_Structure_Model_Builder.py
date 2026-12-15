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
from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog,
    validate_member_assignments, validate_profile_catalog,
)

st.set_page_config(page_title="Main Structure Model Builder", page_icon="🏗️", layout="wide")

if "main_structure_profiles" not in st.session_state:
    st.session_state["main_structure_profiles"] = pd.DataFrame(default_profile_catalog())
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
        profile_row = {"profile_id": "MODEL_DEFAULT", "section_shape": profile["section_shape"],
            "outer_diameter_m": profile.get("outer_diameter_m"), "section_width_m": profile.get("section_width_m"),
            "section_depth_m": profile.get("section_depth_m"), "wall_thickness_m": profile["wall_thickness_m"],
            "material_grade": material, **MATERIALS.get(material, {})}
        catalog = st.session_state["main_structure_profiles"].copy()
        catalog = catalog[catalog["profile_id"].astype(str) != "MODEL_DEFAULT"]
        catalog = pd.concat([catalog, pd.DataFrame([profile_row])], ignore_index=True)
        st.session_state["main_structure_profiles"] = catalog
        for row in members:
            row["profile_id"] = "MODEL_DEFAULT"
            row["material_grade"] = material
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
            profile_row = {"profile_id": "MODEL_DEFAULT", "section_shape": profile["section_shape"],
                "outer_diameter_m": profile.get("outer_diameter_m"), "section_width_m": profile.get("section_width_m"),
                "section_depth_m": profile.get("section_depth_m"), "wall_thickness_m": profile["wall_thickness_m"],
                "material_grade": material, **MATERIALS.get(material, {})}
            catalog = st.session_state["main_structure_profiles"].copy()
            catalog = catalog[catalog["profile_id"].astype(str) != "MODEL_DEFAULT"]
            catalog = pd.concat([catalog, pd.DataFrame([profile_row])], ignore_index=True)
            st.session_state["main_structure_profiles"] = catalog
            for row in members:
                row["profile_id"] = "MODEL_DEFAULT"
                row["material_grade"] = material
            st.session_state["main_structure_members"] = pd.DataFrame(members)
            st.session_state["main_structure_model_source"] = "MANUAL CARTESIAN GRID"
        except Exception as exc:
            st.error(f"Grid generation failed: {exc}")

joints_df = st.session_state.get("main_structure_joints")
members_df = st.session_state.get("main_structure_members")
if joints_df is not None and members_df is not None:
    st.divider()
    st.subheader("Edit main structure geometry")
    st.caption("Joint IDs and member connectivity remain the canonical geometry identity for future FEM handoff.")
    joints_df = st.data_editor(joints_df, num_rows="dynamic", use_container_width=True, key="main_structure_joint_editor")
    st.session_state["main_structure_joints"] = joints_df

    st.subheader("Stage 2 · Structural section and connection assignment")
    st.markdown("#### A. Section profile library")
    st.caption("Create distinct profiles and assign them to individual members. Values are nominal input properties; confirm against certified mill data and project specifications.")
    profiles_df = st.data_editor(
        st.session_state["main_structure_profiles"], num_rows="dynamic", use_container_width=True,
        key="main_structure_profile_editor",
        column_config={
            "profile_id": st.column_config.TextColumn("Profile ID", required=True),
            "section_shape": st.column_config.SelectboxColumn("Shape", options=["PIPE", "BOX", "RHS", "SHS"], required=True),
            "outer_diameter_m": st.column_config.NumberColumn("Pipe OD (m)", format="%.4f"),
            "section_width_m": st.column_config.NumberColumn("Box width B (m)", format="%.4f"),
            "section_depth_m": st.column_config.NumberColumn("Box depth H (m)", format="%.4f"),
            "wall_thickness_m": st.column_config.NumberColumn("Wall (m)", format="%.4f", required=True),
            "material_grade": st.column_config.SelectboxColumn("Default material", options=list(MATERIALS) + ["Other / user-defined"]),
            "fy_mpa": st.column_config.NumberColumn("Yield fy (MPa)", min_value=1.0),
            "fu_mpa": st.column_config.NumberColumn("Tensile fu (MPa)", min_value=1.0),
            "elastic_modulus_mpa": st.column_config.NumberColumn("Elastic modulus E (MPa)", min_value=1.0),
            "density_kg_m3": st.column_config.NumberColumn("Density (kg/m³)", min_value=1.0),
        })
    st.session_state["main_structure_profiles"] = profiles_df
    profile_check = validate_profile_catalog(profiles_df.to_dict("records"))
    if not profile_check["valid"]:
        st.warning("Profile library requires correction.")
        for issue in profile_check["issues"]:
            st.write(f"- {issue}")

    st.markdown("#### B. Assign profiles and materials per member")
    members_df = members_df.copy()
    assignment_defaults = {
        "profile_id": "MODEL_DEFAULT", "material_grade": "S355",
        "section_roll_deg": 0.0, "local_y_reference": "GLOBAL_Z",
        "start_connection_type": "WELDED", "end_connection_type": "WELDED",
        "start_connection_id": "", "end_connection_id": "",
        "start_bolt_count": 4, "start_bolt_diameter_mm": 20.0, "start_weld_leg_mm": 8.0,
        "end_bolt_count": 4, "end_bolt_diameter_mm": 20.0, "end_weld_leg_mm": 8.0,
    }
    for column, default in assignment_defaults.items():
        if column not in members_df.columns:
            members_df[column] = default
        else:
            members_df[column] = members_df[column].where(members_df[column].notna(), default)
    for row_index, row in members_df.iterrows():
        if not str(row.get("start_connection_id", "")).strip():
            members_df.at[row_index, "start_connection_id"] = f'CONN_{row.get("start_joint", "START")}'
        if not str(row.get("end_connection_id", "")).strip():
            members_df.at[row_index, "end_connection_id"] = f'CONN_{row.get("end_joint", "END")}'
    profile_ids = profiles_df["profile_id"].dropna().astype(str).tolist() if "profile_id" in profiles_df else []
    if "MODEL_DEFAULT" in profile_ids:
        pass
    elif profile_ids:
        members_df["profile_id"] = members_df["profile_id"].where(members_df["profile_id"].isin(profile_ids), profile_ids[0])
    members_df = st.data_editor(
        members_df, num_rows="dynamic", use_container_width=True, key="main_structure_member_assignment_editor",
        column_config={
            "member_id": st.column_config.TextColumn("Member ID", disabled=True),
            "profile_id": st.column_config.SelectboxColumn("Section profile", options=profile_ids, required=True),
            "material_grade": st.column_config.SelectboxColumn("Material", options=list(MATERIALS) + ["Other / user-defined"]),
            "section_roll_deg": st.column_config.NumberColumn("Section roll β (deg)", help="Rotation about member local longitudinal x-axis."),
            "local_y_reference": st.column_config.SelectboxColumn("Local y reference", options=["GLOBAL_Z", "GLOBAL_Y", "GLOBAL_X"]),
            "start_connection_type": st.column_config.SelectboxColumn("Start connection", options=["NONE", "BOLTED", "WELDED"]),
            "end_connection_type": st.column_config.SelectboxColumn("End connection", options=["NONE", "BOLTED", "WELDED"]),
            "start_connection_id": st.column_config.TextColumn("Start connection ID"),
            "end_connection_id": st.column_config.TextColumn("End connection ID"),
            "start_bolt_count": st.column_config.NumberColumn("Start bolts", min_value=1, step=1),
            "start_bolt_diameter_mm": st.column_config.NumberColumn("Start bolt Ø (mm)", min_value=1.0),
            "start_weld_leg_mm": st.column_config.NumberColumn("Start weld leg (mm)", min_value=1.0),
            "end_bolt_count": st.column_config.NumberColumn("End bolts", min_value=1, step=1),
            "end_bolt_diameter_mm": st.column_config.NumberColumn("End bolt Ø (mm)", min_value=1.0),
            "end_weld_leg_mm": st.column_config.NumberColumn("End weld leg (mm)", min_value=1.0),
        })
    st.session_state["main_structure_members"] = members_df
    assignment_check = validate_member_assignments(members_df.to_dict("records"), profiles_df.to_dict("records"))
    if assignment_check["valid"]:
        st.success("Section, material, orientation and end-connection assignments passed input validation.")
    else:
        st.warning("Member assignment needs correction before it can be published.")
        for issue in assignment_check["issues"]:
            st.write(f"- {issue}")

    st.markdown("#### C. Material property register")
    material_rows = []
    for grade, props in MATERIALS.items():
        material_rows.append({"material_grade": grade, **props})
    st.dataframe(pd.DataFrame(material_rows), use_container_width=True, hide_index=True)
    st.caption("Nominal reference values only. No temperature reduction, toughness, weldability, thickness-dependent yield strength, mill certificate or project-specific material verification is included.")

    legacy_joints, _ = to_legacy_geometry(joints_df.to_dict("records"), members_df.to_dict("records"))
    try:
        assigned_members = apply_member_assignments(members_df.to_dict("records"), profiles_df.to_dict("records"))
    except ValueError:
        assigned_members = members_df.to_dict("records")
    _, legacy_members = to_legacy_geometry(joints_df.to_dict("records"), assigned_members)
    geometry_report = validate_geometry(legacy_joints, legacy_members)
    geometry_valid = geometry_report["valid"]
    assignment_valid = assignment_check["valid"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Joints", geometry_report["joint_count"])
    c2.metric("Members", geometry_report["member_count"])
    c3.metric("Geometry integrity", "PASS" if geometry_valid else "REVIEW")
    c4.metric("Assignments", "PASS" if assignment_valid else "REVIEW")
    if geometry_valid and assignment_valid:
        st.success("Geometry and member assignment input checks passed. This is not design acceptance.")
    else:
        st.warning("Resolve geometry and assignment issues before publishing the model.")

    node_map = {str(r["joint_id"]): r for r in legacy_joints}
    fig = go.Figure()
    for member in legacy_members:
        a, b = node_map.get(str(member.get("start_joint"))), node_map.get(str(member.get("end_joint")))
        if a is None or b is None:
            continue
        fig.add_trace(go.Scatter3d(x=[a["x_m"], b["x_m"]], y=[a["y_m"], b["y_m"]],
            z=[a["z_m"], b["z_m"]], mode="lines", line={"width": 5},
            name=str(member.get("member_type", "MEMBER")), showlegend=False,
            hovertemplate=f'{member["member_id"]} · {member.get("profile_id", "UNASSIGNED")}<extra></extra>'))
    if legacy_joints:
        fig.add_trace(go.Scatter3d(x=[r["x_m"] for r in legacy_joints],
            y=[r["y_m"] for r in legacy_joints], z=[r["z_m"] for r in legacy_joints],
            mode="markers+text", text=[r["joint_id"] for r in legacy_joints],
            textposition="top center", marker={"size": 4}, name="Joints"))
    fig.update_layout(height=650, scene={"xaxis_title":"X (m)", "yaxis_title":"Y (m)",
        "zaxis_title":"Z (m)", "aspectmode":"data"}, margin={"l":0,"r":0,"t":10,"b":0})
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f'Model source: {st.session_state.get("main_structure_model_source", "USER MODEL")}')
    st.warning("3D view is a member centerline preview, not a finite-element stress contour. No stiffness, stress, buckling, fatigue or code resistance is calculated here.")

    if st.button("Publish assigned model to shared geometry register", type="primary",
                 disabled=not (geometry_valid and assignment_valid)):
        st.session_state["geometry_joints"] = pd.DataFrame(legacy_joints)
        st.session_state["geometry_members"] = pd.DataFrame(legacy_members)
        st.session_state["geometry_validation_report"] = geometry_report
        st.session_state["main_structure_model"] = {
            "schema_version": "2.1", "model_source": st.session_state.get("main_structure_model_source"),
            "joints": legacy_joints, "members": legacy_members,
            "profile_catalog": profiles_df.to_dict("records"),
            "geometry_validation": geometry_report, "assignment_validation": assignment_check,
            "fem_handoff": {"node_identity": "joint_id", "member_connectivity": ["start_joint", "end_joint"],
                "section_profile": "profile_id + section dimensions", "material": "material_grade + material_properties",
                "local_axes": ["local_y_reference", "section_roll_deg"],
                "end_connections": ["start_connection_type", "end_connection_type"],
                "status": "INPUTS_ASSIGNED_NOT_SOLVED"},
            "engineering_status": "REVIEW REQUIRED",
        }
        st.success("Assigned model published to shared Geometry Builder session and canonical FEM handoff record.")

    payload = {
        "schema_version": "2.1", "record_type": "main_structure_model",
        "model_source": st.session_state.get("main_structure_model_source"),
        "joints": legacy_joints, "members": legacy_members,
        "profile_catalog": profiles_df.to_dict("records"),
        "geometry_validation": geometry_report, "assignment_validation": assignment_check,
        "fem_handoff": {"node_identity": "joint_id", "member_connectivity": ["start_joint", "end_joint"],
            "section_profile": "profile_id + section dimensions", "material": "material_grade + material_properties",
            "local_axes": ["local_y_reference", "section_roll_deg"],
            "end_connections": ["start_connection_type", "end_connection_type"],
            "status": "INPUTS_ASSIGNED_NOT_SOLVED"},
        "engineering_status": "REVIEW REQUIRED",
    }
    st.download_button("Export canonical assigned model JSON", json.dumps(payload, indent=2, default=str).encode(),
        "main_structure_assigned_model.json", "application/json")
