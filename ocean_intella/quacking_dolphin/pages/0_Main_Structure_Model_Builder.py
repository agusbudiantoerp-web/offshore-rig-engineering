"""Main structure model builder; canonical source for downstream geometry and FEM."""
from __future__ import annotations

import json
import sys
import itertools
import numpy as np
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_plotly_events import plotly_events

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engineering_validation.geometry.main_structure_model import (
    build_manual_grid, build_template, to_legacy_geometry,
)
from engineering_validation.geometry.cad_workspace import add_node, connect_nodes, delete_node
from engineering_validation.geometry.geometry_register import validate_geometry
from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog, infer_local_y_reference, update_member_assignment,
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

mode = st.radio("Modeling mode", ["3D CAD manual drawing", "Template structure", "Manual grid"], horizontal=True, key="main_model_mode")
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

if mode == "3D CAD manual drawing":
    st.divider()
    st.subheader("3D CAD Workspace · Manual Jacket Geometry")
    st.caption("Klik titik snap pada area 3D untuk menempatkan node. Pada mode Connect, klik dua node secara berurutan untuk memilih konektivitas element.")
    if "main_structure_joints" not in st.session_state:
        st.session_state["main_structure_joints"] = pd.DataFrame(columns=["joint_id", "x_m", "y_m", "z_m"])
    if "main_structure_members" not in st.session_state:
        st.session_state["main_structure_members"] = pd.DataFrame(columns=["member_id", "member_type", "start_joint", "end_joint"])
    if "cad_selected_nodes" not in st.session_state:
        st.session_state["cad_selected_nodes"] = []
    cad_mode = st.radio("CAD tool", ["Place node", "Connect elements", "Select / inspect"], horizontal=True, key="cad_tool_mode")
    w1, w2, w3, w4 = st.columns(4)
    with w1:
        snap_step = st.number_input("Snap spacing (m)", min_value=0.25, max_value=10.0, value=2.0, step=0.25, key="cad_snap_step")
    with w2:
        x_extent = st.number_input("Workspace X max (m)", min_value=1.0, max_value=200.0, value=24.0, step=1.0, key="cad_x_extent")
    with w3:
        y_extent = st.number_input("Workspace Y max (m)", min_value=1.0, max_value=200.0, value=24.0, step=1.0, key="cad_y_extent")
    with w4:
        z_extent = st.number_input("Workspace Z max (m)", min_value=1.0, max_value=200.0, value=30.0, step=1.0, key="cad_z_extent")
    x_values = np.arange(0.0, float(x_extent) + snap_step * 0.5, float(snap_step))
    y_values = np.arange(0.0, float(y_extent) + snap_step * 0.5, float(snap_step))
    z_values = np.arange(0.0, float(z_extent) + snap_step * 0.5, float(snap_step))
    snap_count = len(x_values) * len(y_values) * len(z_values)
    show_snap = cad_mode == "Place node"
    if show_snap and snap_count > 5000:
        st.warning(f"Snap grid contains {snap_count:,} points. Increase snap spacing to 5,000 points or fewer.")
    joints_now = st.session_state["main_structure_joints"].to_dict("records")
    members_now = st.session_state["main_structure_members"].to_dict("records")
    node_map_cad = {str(r["joint_id"]): r for r in joints_now if r.get("joint_id")}
    cad_fig = go.Figure()
    for member in members_now:
        a = node_map_cad.get(str(member.get("start_joint")))
        b = node_map_cad.get(str(member.get("end_joint")))
        if a is not None and b is not None:
            cad_fig.add_trace(go.Scatter3d(
                x=[float(a["x_m"]), float(b["x_m"])], y=[float(a["y_m"]), float(b["y_m"])],
                z=[float(a["z_m"]), float(b["z_m"])], mode="lines",
                line={"width": 9 if str(member.get("member_id")) == st.session_state.get("cad_selected_member") else 5},
                customdata=[str(member.get("member_id")), str(member.get("member_id"))],
                name=str(member.get("member_id", "Element")),
                hovertemplate=f'{member.get("member_id", "Element")} · {member.get("start_joint")} → {member.get("end_joint")}<extra></extra>'))
    if show_snap and snap_count <= 5000:
        snap_points = list(itertools.product(x_values, y_values, z_values))
        cad_fig.add_trace(go.Scatter3d(
            x=[p[0] for p in snap_points], y=[p[1] for p in snap_points], z=[p[2] for p in snap_points],
            mode="markers", marker={"size": 3, "opacity": 0.18}, name="Snap points",
            hovertemplate="Create node here<br>X=%{x:.3f} m<br>Y=%{y:.3f} m<br>Z=%{z:.3f} m<extra></extra>"))
    if joints_now:
        selected = set(st.session_state["cad_selected_nodes"])
        cad_fig.add_trace(go.Scatter3d(
            x=[float(r["x_m"]) for r in joints_now], y=[float(r["y_m"]) for r in joints_now],
            z=[float(r["z_m"]) for r in joints_now], mode="markers+text",
            text=[str(r["joint_id"]) for r in joints_now], textposition="top center",
            customdata=[str(r["joint_id"]) for r in joints_now],
            marker={"size": [9 if str(r["joint_id"]) in selected else 5 for r in joints_now]},
            name="Nodes", hovertemplate="%{customdata}<br>X=%{x:.3f}<br>Y=%{y:.3f}<br>Z=%{z:.3f}<extra></extra>"))
    cad_fig.update_layout(height=680, clickmode="event+select",
        scene={"xaxis_title":"X (m)", "yaxis_title":"Y (m)", "zaxis_title":"Z (m)",
               "aspectmode":"data", "xaxis":{"range":[0,float(x_extent)]},
               "yaxis":{"range":[0,float(y_extent)]}, "zaxis":{"range":[0,float(z_extent)]}},
        margin={"l":0,"r":0,"t":10,"b":0})
    st.markdown("**3D work area** — rotate, pan, zoom, then click a snap point or node.")
    clicked = plotly_events(cad_fig, click_event=True, select_event=False, hover_event=False,
                            override_height=680, key="jacket_cad_3d_click")
    if clicked:
        event = clicked[-1]
        if cad_mode == "Place node" and snap_count <= 5000:
            xyz = (round(float(event.get("x", 0.0)), 6), round(float(event.get("y", 0.0)), 6),
                   round(float(event.get("z", 0.0)), 6))
            signature = ("place",) + xyz
            if st.session_state.get("cad_last_event") != signature:
                try:
                    new_joints, new_id = add_node(joints_now, *xyz)
                    st.session_state["main_structure_joints"] = pd.DataFrame(new_joints)
                    st.session_state["main_structure_model_source"] = "MANUAL 3D CAD"
                    st.session_state["cad_last_event"] = signature
                    st.session_state["cad_selected_nodes"] = [new_id]
                    st.success(f"Node {new_id} created at X={xyz[0]:.3f}, Y={xyz[1]:.3f}, Z={xyz[2]:.3f} m.")
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
        elif cad_mode in ("Connect elements", "Select / inspect"):
            if cad_mode == "Select / inspect" and event.get("customdata"):
                member_candidate = event.get("customdata")
                if isinstance(member_candidate, (list, tuple)):
                    member_candidate = member_candidate[0] if member_candidate else None
                if member_candidate and any(str(m.get("member_id")) == str(member_candidate) for m in members_now):
                    st.session_state["cad_selected_member"] = str(member_candidate)
                    st.session_state["cad_last_event"] = ("member", str(member_candidate))
                    st.rerun()
            node_id = event.get("customdata")
            if isinstance(node_id, (list, tuple)):
                node_id = node_id[0] if node_id else None
            if node_id is None:
                candidates = sorted(node_map_cad.items(), key=lambda kv: (
                    (float(kv[1]["x_m"])-float(event.get("x", 0)))**2 +
                    (float(kv[1]["y_m"])-float(event.get("y", 0)))**2 +
                    (float(kv[1]["z_m"])-float(event.get("z", 0)))**2))
                node_id = candidates[0][0] if candidates else None
            if node_id in node_map_cad:
                signature = (cad_mode, str(node_id))
                if st.session_state.get("cad_last_event") != signature:
                    if cad_mode == "Connect elements":
                        chosen = list(st.session_state["cad_selected_nodes"])
                        if str(node_id) not in chosen:
                            chosen.append(str(node_id))
                        st.session_state["cad_selected_nodes"] = chosen[-2:]
                    else:
                        st.session_state["cad_selected_nodes"] = [str(node_id)]
                    st.session_state["cad_last_event"] = signature
                    st.rerun()
    if cad_mode == "Connect elements":
        chosen_nodes = list(st.session_state["cad_selected_nodes"])
        st.write("Selected connection nodes:", " → ".join(chosen_nodes) if chosen_nodes else "Click the first node, then the second node.")
        if len(chosen_nodes) == 2:
            if st.button("Create element between selected nodes", type="primary", key="cad_create_element"):
                try:
                    new_members, new_id = connect_nodes(
                        joints_now, members_now, chosen_nodes[0], chosen_nodes[1], profile
                    )
                    # Give each CAD-created member its own immutable profile record.
                    # A later element creation must not silently change earlier members.
                    profile_id = f"CAD_PROFILE_{new_id}"
                    model_row = {"profile_id": profile_id, "section_shape": profile["section_shape"],
                        "outer_diameter_m": profile.get("outer_diameter_m"), "section_width_m": profile.get("section_width_m"),
                        "section_depth_m": profile.get("section_depth_m"), "wall_thickness_m": profile["wall_thickness_m"],
                        "material_grade": material, **MATERIALS.get(material, {})}
                    catalog = st.session_state["main_structure_profiles"].copy()
                    catalog = catalog[catalog["profile_id"].astype(str) != profile_id]
                    catalog = pd.concat([catalog, pd.DataFrame([model_row])], ignore_index=True)
                    st.session_state["main_structure_profiles"] = catalog
                    new_members[-1]["profile_id"] = profile_id
                    new_members[-1]["material_grade"] = material
                    st.session_state["main_structure_members"] = pd.DataFrame(new_members)
                    st.session_state["main_structure_model_source"] = "MANUAL 3D CAD"
                    st.session_state["cad_selected_nodes"] = []
                    st.session_state.pop("cad_last_event", None)
                    st.success(f"Element {new_id} created.")
                    st.rerun()
                except (ValueError, KeyError) as exc:
                    st.error(str(exc))
    elif cad_mode == "Select / inspect":
        chosen = list(st.session_state["cad_selected_nodes"])
        if chosen:
            st.info(f"Selected node: {chosen[-1]}. Edit exact X/Y/Z values in the node table below.")
    st.caption("Snap points are selectable 3D construction points, not arbitrary free-space ray picking. Exact coordinates remain editable in the canonical node table. CAD edits are stored in the same joint/member records used by the existing geometry and FEM handoff.")
    st.divider()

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
elif mode == "Manual grid":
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
    st.markdown("#### Node editing and deletion safeguards")
    current_node_ids = joints_df["joint_id"].dropna().astype(str).tolist() if "joint_id" in joints_df else []
    if current_node_ids:
        node_to_delete = st.selectbox("Delete unused node", current_node_ids, key="cad_node_delete_picker")
        if st.button("Delete selected node", key="cad_delete_node"):
            try:
                remaining = delete_node(joints_df.to_dict("records"), members_df.to_dict("records"), node_to_delete)
                st.session_state["main_structure_joints"] = pd.DataFrame(remaining)
                st.session_state["cad_selected_nodes"] = [n for n in st.session_state.get("cad_selected_nodes", []) if n != node_to_delete]
                st.session_state.pop("cad_last_event", None)
                st.success(f"Node {node_to_delete} deleted.")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    st.caption("Koordinat node dapat diedit langsung pada tabel di atas. Node yang masih dipakai element tidak dapat dihapus sampai konektivitasnya dilepas.")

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
        "section_roll_deg": 0.0, "local_y_reference": "",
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
    joint_lookup = {str(r["joint_id"]): r for r in joints_df.to_dict("records")}
    for row_index, row in members_df.iterrows():
        if not str(row.get("start_connection_id", "")).strip():
            members_df.at[row_index, "start_connection_id"] = f'CONN_{row.get("start_joint", "START")}'
        if not str(row.get("end_connection_id", "")).strip():
            members_df.at[row_index, "end_connection_id"] = f'CONN_{row.get("end_joint", "END")}'
        if not str(row.get("local_y_reference", "")).strip():
            start = joint_lookup.get(str(row.get("start_joint")))
            end = joint_lookup.get(str(row.get("end_joint")))
            if start is not None and end is not None:
                members_df.at[row_index, "local_y_reference"] = infer_local_y_reference(
                    [start["x_m"], start["y_m"], start["z_m"]],
                    [end["x_m"], end["y_m"], end["z_m"]],
                )
    profile_ids = profiles_df["profile_id"].dropna().astype(str).tolist() if "profile_id" in profiles_df else []
    if "MODEL_DEFAULT" in profile_ids:
        pass
    elif profile_ids:
        members_df["profile_id"] = members_df["profile_id"].where(members_df["profile_id"].isin(profile_ids), profile_ids[0])
    members_before_edit = members_df.to_dict("records")
    members_edited = st.data_editor(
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
    assignment_fields = (
        "profile_id", "material_grade", "section_roll_deg", "local_y_reference",
        "start_connection_type", "end_connection_type", "start_connection_id", "end_connection_id",
        "start_bolt_count", "start_bolt_diameter_mm", "start_weld_leg_mm",
        "end_bolt_count", "end_bolt_diameter_mm", "end_weld_leg_mm",
    )
    working_members = [dict(row) for row in members_before_edit]
    original_ids = {str(row.get("member_id")) for row in members_before_edit}
    edited_records = members_edited.to_dict("records")
    edited_ids = {str(row.get("member_id")) for row in edited_records}
    for edited_row in edited_records:
        member_id = str(edited_row.get("member_id", ""))
        if member_id in original_ids:
            updates = {field: edited_row.get(field) for field in assignment_fields}
            working_members = update_member_assignment(working_members, member_id, updates)
        else:
            working_members.append(dict(edited_row))
    members_df = pd.DataFrame([
        row for row in working_members
        if str(row.get("member_id", "")) in edited_ids
    ])
    st.session_state["main_structure_members"] = members_df
    st.markdown("#### Element selection and deletion")
    existing_member_ids = members_df["member_id"].dropna().astype(str).tolist() if "member_id" in members_df else []
    if existing_member_ids:
        preferred = st.session_state.get("cad_selected_member")
        if preferred not in existing_member_ids:
            preferred = existing_member_ids[0]
        selected_member_id = st.selectbox("Inspect / delete element", existing_member_ids,
            index=existing_member_ids.index(preferred), key="cad_member_inspect_picker")
        selected_member_row = members_df[members_df["member_id"].astype(str) == selected_member_id]
        if not selected_member_row.empty:
            st.json(selected_member_row.iloc[0].to_dict())
        if st.button("Delete selected element", key="cad_delete_member"):
            st.session_state["main_structure_members"] = members_df[
                members_df["member_id"].astype(str) != selected_member_id].reset_index(drop=True)
            st.session_state.pop("cad_selected_member", None)
            st.session_state.pop("cad_last_event", None)
            st.success(f"Element {selected_member_id} deleted.")
            st.rerun()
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
