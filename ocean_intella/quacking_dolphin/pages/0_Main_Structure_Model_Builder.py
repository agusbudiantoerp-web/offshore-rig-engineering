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

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engineering_validation.geometry.cad_plotly_click import cad_plotly_click
from engineering_validation.geometry.main_structure_model import (
    build_manual_grid, build_template, to_legacy_geometry, serialize_canonical_model, deserialize_canonical_model,
    canonical_model_signature, invalidate_stale_fem_results,
)
from engineering_validation.geometry.cad_workspace import add_node, connect_nodes, delete_node, delete_node_and_connected_elements, build_canonical_handoff, resolve_plotly_click_target
from engineering_validation.geometry.geometry_register import validate_geometry
from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog, infer_local_y_reference, update_member_assignment,
    validate_member_assignments, validate_profile_catalog,
)
from engineering_validation.geometry.member_section_display import member_section_mesh
from engineering_validation.geometry.member_junction_diagnostics import diagnose_member_junctions


if "main_structure_profiles" not in st.session_state:
    st.session_state["main_structure_profiles"] = pd.DataFrame(default_profile_catalog())
if "main_structure_editor_revision" not in st.session_state:
    st.session_state["main_structure_editor_revision"] = 0


def _bump_main_structure_editor_revision():
    """Invalidate stale data-editor snapshots after canonical geometry changes."""
    st.session_state["main_structure_editor_revision"] += 1

st.title("Main Structure Model Builder")
st.caption("CANONICAL STRUCTURE GEOMETRY · TEMPLATE OR MANUAL GRID · FEM-READY DATA CONTRACT")

st.info(
    "Model ini adalah sumber geometri utama. Joint ID, member ID, koordinat global, "
    "profil penampang, dan konektivitas disimpan dalam format yang dapat dibaca Geometry Builder lama."
)

st.subheader("Canonical model JSON import")
uploaded_model = st.file_uploader(
    "Import canonical assigned model JSON", type=["json"],
    key="main_structure_canonical_json_import",
)
if st.button("Validate and load imported model", disabled=uploaded_model is None,
             key="main_structure_import_json"):
    try:
        restored = deserialize_canonical_model(uploaded_model.getvalue())
        st.session_state["main_structure_joints"] = pd.DataFrame(restored["joints"])
        st.session_state["main_structure_members"] = pd.DataFrame(restored["members"])
        st.session_state["main_structure_profiles"] = pd.DataFrame(restored["profile_catalog"])
        st.session_state["main_structure_model_source"] = restored.get("model_source", "IMPORTED CANONICAL MODEL")
        st.session_state["main_structure_model"] = restored
        st.session_state["main_structure_model_metadata"] = restored.get("model_metadata", {})
        st.session_state["geometry_joints"] = pd.DataFrame(restored["joints"])
        st.session_state["geometry_members"] = pd.DataFrame(restored["members"])
        st.session_state["geometry_validation_report"] = restored["geometry_validation"]
        _bump_main_structure_editor_revision()
        st.session_state["main_structure_import_status"] = (
            "Canonical model JSON passed validation and was loaded into the shared model session."
        )
        st.rerun()
    except Exception as exc:
        st.error("Canonical model import blocked: " + str(exc))

# Keep the successful import acknowledgement visible after st.rerun().
import_status = st.session_state.pop("main_structure_import_status", None)
if import_status:
    st.success(import_status)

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
    active_model_metadata = st.session_state.get("main_structure_model_metadata", {})
    active_structure_type = str(
        active_model_metadata.get("structure_type")
        or ("PIPE RACK" if "PIPE RACK" in str(st.session_state.get("main_structure_model_source", "")).upper()
            else "CUSTOM STRUCTURE")
    ).upper()
    st.subheader(f"3D CAD Workspace · {active_structure_type} Geometry")
    if active_structure_type == "PIPE RACK":
        st.info(
            "Pipe Rack model aktif dari Custom Pipe Rack Generator. "
            "Edit node, member, section profile dan material di workspace ini; "
            "gunakan Publish assigned model untuk memperbarui shared geometry/FEM handoff."
        )
    st.caption("Klik titik snap pada area 3D untuk menempatkan node. Pada mode Connect, klik dua node secara berurutan untuk membuat element. Pada mode Delete node, pilih node lalu tentukan apakah element yang terhubung juga harus dihapus.")
    if "main_structure_joints" not in st.session_state:
        st.session_state["main_structure_joints"] = pd.DataFrame(columns=["joint_id", "x_m", "y_m", "z_m"])
    if "main_structure_members" not in st.session_state:
        st.session_state["main_structure_members"] = pd.DataFrame(columns=["member_id", "member_type", "start_joint", "end_joint"])
    if "cad_selected_nodes" not in st.session_state:
        st.session_state["cad_selected_nodes"] = []
    if "cad_click_nonce" not in st.session_state:
        st.session_state["cad_click_nonce"] = 0
    # CAD history stores canonical geometry snapshots so undo/redo never edits the FEM handoff separately.
    for history_key in ("cad_undo_stack", "cad_redo_stack"):
        if history_key not in st.session_state:
            st.session_state[history_key] = []

    def _cad_snapshot():
        return {
            "joints": st.session_state["main_structure_joints"].to_dict("records"),
            "members": st.session_state["main_structure_members"].to_dict("records"),
            "profiles": st.session_state["main_structure_profiles"].to_dict("records"),
            "source": st.session_state.get("main_structure_model_source", "MANUAL 3D CAD"),
        }

    def _cad_restore(snapshot):
        st.session_state["main_structure_joints"] = pd.DataFrame(snapshot["joints"])
        st.session_state["main_structure_members"] = pd.DataFrame(snapshot["members"])
        _bump_main_structure_editor_revision()
        st.session_state["main_structure_profiles"] = pd.DataFrame(snapshot["profiles"])
        st.session_state["main_structure_model_source"] = snapshot["source"]
        st.session_state["cad_selected_nodes"] = []
        st.session_state["cad_selected_member"] = None
        st.session_state["cad_last_event"] = None
        st.session_state["cad_click_nonce"] += 1

    def _cad_record_change(before):
        st.session_state["cad_undo_stack"].append(before)
        st.session_state["cad_redo_stack"] = []

    tool_col, undo_col, redo_col = st.columns([3, 1, 1])
    with tool_col:
        cad_mode = st.selectbox(
            "CAD menu",
            ["Place node", "Element · Connect nodes", "Node · Delete", "Select / inspect"],
            index=["Place node", "Element · Connect nodes", "Node · Delete", "Select / inspect"].index(
                st.session_state.get("cad_tool_mode", "Place node")
                if st.session_state.get("cad_tool_mode", "Place node") in
                ["Place node", "Element · Connect nodes", "Node · Delete", "Select / inspect"]
                else "Place node"
            ),
            key="cad_menu_selection",
        )
    cad_mode = {
        "Element · Connect nodes": "Connect elements",
        "Node · Delete": "Delete node",
    }.get(cad_mode, cad_mode)
    with undo_col:
        if st.button("↶ Undo", disabled=not st.session_state["cad_undo_stack"], key="cad_undo_action", use_container_width=True):
            st.session_state["cad_redo_stack"].append(_cad_snapshot())
            _cad_restore(st.session_state["cad_undo_stack"].pop())
            st.rerun()
    with redo_col:
        if st.button("↷ Redo", disabled=not st.session_state["cad_redo_stack"], key="cad_redo_action", use_container_width=True):
            st.session_state["cad_undo_stack"].append(_cad_snapshot())
            _cad_restore(st.session_state["cad_redo_stack"].pop())
            st.rerun()
    st.caption(
        f"History: {len(st.session_state['cad_undo_stack'])} undo · "
        f"{len(st.session_state['cad_redo_stack'])} redo"
    )
    if st.session_state.get("cad_previous_tool") != cad_mode:
        st.session_state["cad_selected_nodes"] = []
        st.session_state["cad_last_event"] = None
        st.session_state["cad_previous_tool"] = cad_mode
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
    member_trace_ids = []
    for member in members_now:
        a = node_map_cad.get(str(member.get("start_joint")))
        b = node_map_cad.get(str(member.get("end_joint")))
        if a is not None and b is not None:
            member_trace_ids.append(str(member.get("member_id")))
            cad_fig.add_trace(go.Scatter3d(
                x=[float(a["x_m"]), float(b["x_m"])], y=[float(a["y_m"]), float(b["y_m"])],
                z=[float(a["z_m"]), float(b["z_m"])], mode="lines",
                line={"width": 9 if str(member.get("member_id")) == st.session_state.get("cad_selected_member") else 5},
                customdata=[str(member.get("member_id")), str(member.get("member_id"))],
                name=str(member.get("member_id", "Element")),
                hovertemplate=f'{member.get("member_id", "Element")} · {member.get("start_joint")} → {member.get("end_joint")}<extra></extra>'))
    snap_points = []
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
    st.caption(f"CAD state: {len(joints_now)} nodes · {len(members_now)} elements")
    st.markdown("**3D work area** — rotate, pan, zoom, then click a snap point or node. Use the CAD menu for node placement/deletion or **Element · Connect nodes** to create a member between two nodes. Undo/Redo applies to geometry edits.")
    clicked_points = cad_plotly_click(
        cad_fig, key=f"jacket_cad_3d_click_{cad_mode}_{st.session_state['cad_click_nonce']}",
        mode=cad_mode, height=680
    )
    if clicked_points:
        event = clicked_points[-1]
        target = resolve_plotly_click_target(
            event, cad_mode, member_trace_ids, joints_now, snap_points
        )
        if target and target["kind"] == "snap_node":
            xyz = tuple(round(float(v), 6) for v in target["xyz"])
            signature = ("place",) + xyz
            if st.session_state.get("cad_last_event") != signature:
                try:
                    before_change = _cad_snapshot()
                    new_joints, new_id = add_node(joints_now, *xyz)
                    st.session_state["main_structure_joints"] = pd.DataFrame(new_joints)
                    _bump_main_structure_editor_revision()
                    st.session_state["main_structure_model_source"] = "MANUAL 3D CAD"
                    st.session_state["cad_last_event"] = signature
                    st.session_state["cad_selected_nodes"] = [new_id]
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
        elif target and target["kind"] == "member":
            member_candidate = target["member_id"]
            signature = ("member", member_candidate)
            if st.session_state.get("cad_last_event") != signature:
                st.session_state["cad_selected_member"] = member_candidate
                st.session_state["cad_last_event"] = signature
                st.rerun()
        elif target and target["kind"] == "node":
            node_id = target["joint_id"]
            signature = (cad_mode, node_id)
            if st.session_state.get("cad_last_event") != signature:
                if cad_mode == "Connect elements":
                    chosen = list(st.session_state["cad_selected_nodes"])
                    if node_id not in chosen:
                        chosen.append(node_id)
                    st.session_state["cad_selected_nodes"] = chosen[-2:]
                else:
                    st.session_state["cad_selected_nodes"] = [node_id]
                st.session_state["cad_last_event"] = signature
                st.rerun()
    if cad_mode == "Connect elements":
        chosen_nodes = list(st.session_state["cad_selected_nodes"])
        st.caption("Selected connection nodes: " + (" → ".join(chosen_nodes) if chosen_nodes else "Click the first node, then the second node."))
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
                    _bump_main_structure_editor_revision()
                    st.session_state["main_structure_model_source"] = "MANUAL 3D CAD"
                    st.session_state["cad_selected_nodes"] = []
                    st.session_state["cad_last_event"] = None
                    st.session_state["cad_click_nonce"] += 1
                    st.success(f"Element {new_id} created.")
                    st.rerun()
                except (ValueError, KeyError) as exc:
                    st.error(str(exc))
    elif cad_mode == "Delete node":
        chosen = list(st.session_state["cad_selected_nodes"])
        if chosen:
            node_to_remove = chosen[-1]
            connected_ids = [
                str(row.get("member_id", ""))
                for row in members_now
                if node_to_remove in (str(row.get("start_joint")), str(row.get("end_joint")))
            ]
            st.warning(
                f"Selected node: {node_to_remove}. "
                f"Connected elements: {', '.join(connected_ids) if connected_ids else 'none'}."
            )
            cascade_delete = st.checkbox(
                "Also delete all elements connected to this node",
                value=False, key="cad_confirm_cascade_node_delete",
                help="This removes the selected node and every incident element from the current model.",
            )
            if st.button("Delete selected node", type="primary", key="cad_delete_node_from_workspace"):
                try:
                    remaining_joints, remaining_members, removed_ids = delete_node_and_connected_elements(
                        joints_now, members_now, node_to_remove,
                        delete_connected_elements=cascade_delete,
                    )
                    st.session_state["main_structure_joints"] = pd.DataFrame(remaining_joints)
                    st.session_state["main_structure_members"] = pd.DataFrame(remaining_members)
                    _bump_main_structure_editor_revision()
                    st.session_state["cad_selected_nodes"] = []
                    st.session_state["cad_selected_member"] = None
                    st.session_state["cad_last_event"] = None
                    st.session_state["cad_click_nonce"] += 1
                    st.success(
                        f"Node {node_to_remove} deleted. "
                        f"Removed connected elements: {', '.join(removed_ids) if removed_ids else 'none'}."
                    )
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        else:
            st.info("Click a node in the 3D work area, then confirm deletion here.")
    elif cad_mode == "Select / inspect":
        chosen = list(st.session_state["cad_selected_nodes"])
        if chosen:
            st.info(f"Selected node: {chosen[-1]}. Edit exact X/Y/Z values in the node table below.")
    st.caption("Snap points are selectable 3D construction points, not arbitrary free-space ray picking. Exact coordinates remain editable in the canonical node table. CAD edits are stored in the same joint/member records used by the existing geometry and FEM handoff.")
    st.divider()

if mode == "Template structure":
    template = st.selectbox("Structure template", [
        "Fixed jacket (4-leg)", "Fixed jacket (4-leg, tapered)",
        "Fixed jacket (6-leg)", "Portal frame", "Pipe rack"
    ])
    top_span_x = top_span_y = None
    if template == "Fixed jacket (4-leg, tapered)":
        st.markdown("#### Tapered jacket geometry")
        st.caption("Atur jarak antar kaki pada elevasi atas secara terpisah dari dimensi kaki bawah. Taper dibuat simetris terhadap pusat jacket dan berubah linier sepanjang tinggi.")
        tc1, tc2 = st.columns(2)
        with tc1:
            top_span_x = st.number_input("Top leg spacing X (m)", min_value=1.0, max_value=100.0, value=8.0, step=0.5, key="template_jacket_top_x")
        with tc2:
            top_span_y = st.number_input("Top leg spacing Y (m)", min_value=1.0, max_value=100.0, value=8.0, step=0.5, key="template_jacket_top_y")
    c1, c2, c3 = st.columns(3)
    with c1:
        span_x = st.number_input("Bay spacing X (m)", min_value=1.0, max_value=100.0, value=12.0, step=1.0)
    with c2:
        span_y = st.number_input("Bay spacing Y (m)", min_value=1.0, max_value=100.0, value=12.0, step=1.0)
    with c3:
        height = st.number_input("Total height (m)", min_value=1.0, max_value=200.0, value=24.0, step=1.0)
    bays = st.number_input("Vertical bays", min_value=1, max_value=20, value=3, step=1)
    if st.button("Generate template model", type="primary"):
        joints, members = build_template(
            template, span_x, span_y, height, int(bays), profile,
            top_bay_x_m=top_span_x, top_bay_y_m=top_span_y,
        )
        _bump_main_structure_editor_revision()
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
            _bump_main_structure_editor_revision()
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
    joints_df = st.data_editor(joints_df, num_rows="dynamic", use_container_width=True, key=f"main_structure_joint_editor_{st.session_state['main_structure_editor_revision']}")
    st.session_state["main_structure_joints"] = joints_df
    # Preserve explicit supports for surviving canonical joint IDs only.
    # Coordinate edits retain the assignment; deleted/renamed nodes lose it.
    support_register = st.session_state.get("main_structure_support_types", {})
    if isinstance(support_register, dict):
        live_joint_ids = set(joints_df["joint_id"].dropna().astype(str)) if "joint_id" in joints_df else set()
        st.session_state["main_structure_support_types"] = {
            str(jid): support for jid, support in support_register.items()
            if str(jid) in live_joint_ids
        }
    st.markdown("#### Node editing and deletion safeguards")
    current_node_ids = joints_df["joint_id"].dropna().astype(str).tolist() if "joint_id" in joints_df else []
    if current_node_ids:
        node_to_delete = st.selectbox("Delete unused node", current_node_ids, key="cad_node_delete_picker")
        if st.button("Delete selected node", key="cad_delete_node"):
            try:
                remaining = delete_node(joints_df.to_dict("records"), members_df.to_dict("records"), node_to_delete)
                st.session_state["main_structure_joints"] = pd.DataFrame(remaining)
                _bump_main_structure_editor_revision()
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
        members_df, num_rows="dynamic", use_container_width=True, key=f"main_structure_member_assignment_editor_{st.session_state['main_structure_editor_revision']}",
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
            _bump_main_structure_editor_revision()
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

    with st.expander("Member junction topology diagnostics", expanded=False):
        st.caption(
            "Checks shared-node connectivity, member incidence, included centerline angles, "
            "and distinct joint IDs located within the coordinate tolerance. It does not "
            "calculate PIPE/BOX surface intersection or fabrication-joint geometry."
        )
        try:
            junction_report = diagnose_member_junctions(legacy_joints, legacy_members)
            j1, j2, j3 = st.columns(3)
            j1.metric("Shared joints", junction_report["junction_count"])
            j2.metric("Near-coincident pairs", len(junction_report["near_coincident_joint_pairs"]))
            j3.metric("Isolated joints", len(junction_report["isolated_joint_ids"]))
            if junction_report["junctions"]:
                st.dataframe(
                    [{
                        "Joint": row["joint_id"],
                        "Connected members": row["incident_count"],
                        "Member IDs": ", ".join(row["incident_member_ids"]),
                    } for row in junction_report["junctions"]],
                    use_container_width=True, hide_index=True,
                )
                pair_rows = [
                    {
                        "Joint": row["joint_id"],
                        "Member A": pair["member_a"],
                        "Type A": pair["member_type_a"],
                        "Section A": pair["section_shape_a"],
                        "Member B": pair["member_b"],
                        "Type B": pair["member_type_b"],
                        "Section B": pair["section_shape_b"],
                        "Included angle (deg)": round(pair["included_angle_deg"], 3),
                    }
                    for row in junction_report["junctions"]
                    for pair in row["member_pairs"]
                ]
                if pair_rows:
                    st.dataframe(pd.DataFrame(pair_rows), use_container_width=True, hide_index=True)
            if junction_report["near_coincident_joint_pairs"]:
                st.warning(
                    "Distinct joint IDs are within the 1e-6 m coordinate tolerance. "
                    "Review whether these should be merged; no automatic merge is performed."
                )
                st.dataframe(pd.DataFrame(junction_report["near_coincident_joint_pairs"]),
                             use_container_width=True, hide_index=True)
            if junction_report["isolated_joint_ids"]:
                st.warning("Isolated joints detected: " + ", ".join(junction_report["isolated_joint_ids"]))
            st.info(
                "Topology diagnostics only. A shared joint does not prove that tubular/box "
                "surfaces intersect correctly, nor that a weld, saddle, bevel or load-transfer "
                "detail is adequate. Status: REVIEW REQUIRED."
            )
        except (TypeError, ValueError, KeyError) as exc:
            st.warning(f"Junction diagnostics unavailable until geometry references are valid: {exc}")

    # Compare the live CAD draft with the last published model. Any geometry or
    # assignment edit makes prior FEM output unusable, even before republishing.
    draft_signature = None
    if geometry_valid and assignment_valid:
        try:
            draft_model = build_canonical_handoff(
                joints_df.to_dict("records"), members_df.to_dict("records"),
                profiles_df.to_dict("records"),
                st.session_state.get("main_structure_model_source", "USER MODEL"),
                st.session_state.get("main_structure_model_metadata", {}),
            )
            draft_signature = canonical_model_signature(draft_model)
        except (TypeError, ValueError):
            draft_signature = None
    published_model = st.session_state.get("main_structure_model")
    published_signature = (
        canonical_model_signature(published_model)
        if isinstance(published_model, dict) else None
    )
    if draft_signature != published_signature:
        invalidated = invalidate_stale_fem_results(
            st.session_state, draft_signature or "__INVALID_DRAFT__"
        )
        if invalidated:
            st.warning("FEM results invalidated: geometry or member assignments changed. Re-solve after publishing the updated model.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Joints", geometry_report["joint_count"])
    c2.metric("Members", geometry_report["member_count"])
    c3.metric("Geometry integrity", "PASS" if geometry_valid else "REVIEW")
    c4.metric("Assignments", "PASS" if assignment_valid else "REVIEW")
    if geometry_valid and assignment_valid:
        st.success("Geometry and member assignment input checks passed. This is not design acceptance.")
    else:
        st.warning("Resolve geometry and assignment issues before publishing the model.")

    display_mode = st.selectbox(
        "Display mode",
        ["Wireframe / Centerline", "Section Solid · PIPE / BOX dimensions"],
        index=0, key="main_structure_display_mode",
        help="Section Solid draws a hollow visual section from each member assigned profile, local axis and roll angle."
    )
    node_map = {str(r["joint_id"]): r for r in legacy_joints}
    fig = go.Figure()
    display_errors = []
    solid_mesh_count = 0
    for member in legacy_members:
        a, b = node_map.get(str(member.get("start_joint"))), node_map.get(str(member.get("end_joint")))
        if a is None or b is None:
            continue
        hover = f'{member["member_id"]} · {member.get("profile_id", "UNASSIGNED")}'
        if display_mode == "Section Solid · PIPE / BOX dimensions":
            try:
                mesh = member_section_mesh(member, [a["x_m"], a["y_m"], a["z_m"]], [b["x_m"], b["y_m"], b["z_m"]])
                fig.add_trace(go.Mesh3d(x=mesh["x"], y=mesh["y"], z=mesh["z"],
                    i=mesh["i"], j=mesh["j"], k=mesh["k"],
                    color="#1687b8" if mesh["section_shape"] == "PIPE" else "#d58a38",
                    opacity=0.92, flatshading=True, name=hover, showlegend=False,
                    hovertemplate=hover + "<extra></extra>"))
                solid_mesh_count += 1
            except (TypeError, ValueError, KeyError) as exc:
                display_errors.append(f'{member.get("member_id")}: {exc}')
                fig.add_trace(go.Scatter3d(x=[a["x_m"], b["x_m"]], y=[a["y_m"], b["y_m"]],
                    z=[a["z_m"], b["z_m"]], mode="lines", line={"width": 5},
                    name=hover, showlegend=False, hovertemplate=hover + "<extra></extra>"))
        else:
            fig.add_trace(go.Scatter3d(x=[a["x_m"], b["x_m"]], y=[a["y_m"], b["y_m"]],
                z=[a["z_m"], b["z_m"]], mode="lines", line={"width": 5},
                name=hover, showlegend=False, hovertemplate=hover + "<extra></extra>"))
    if legacy_joints:
        fig.add_trace(go.Scatter3d(x=[r["x_m"] for r in legacy_joints],
            y=[r["y_m"] for r in legacy_joints], z=[r["z_m"] for r in legacy_joints],
            mode="markers+text", text=[r["joint_id"] for r in legacy_joints],
            textposition="top center", marker={"size": 4}, name="Joints"))
    fig.update_layout(height=650, scene={"xaxis_title":"X (m)", "yaxis_title":"Y (m)",
        "zaxis_title":"Z (m)", "aspectmode":"data"}, margin={"l":0,"r":0,"t":10,"b":0})
    st.plotly_chart(fig, use_container_width=True)
    if display_mode == "Section Solid · PIPE / BOX dimensions":
        st.caption(f"Section-solid preview: {solid_mesh_count}/{len(legacy_members)} members rendered as meshes.")
    if display_errors:
        st.warning("Some members could not be rendered as solids; centerline fallback was used: " + " | ".join(display_errors))
    st.caption(f'Model source: {st.session_state.get("main_structure_model_source", "USER MODEL")}')
    st.warning("Section Solid is a nominal hollow-section geometry preview using assigned dimensions. It does not model welds, bevels, tubular intersections, fabrication tolerances or FEM stress; engineering status remains REVIEW REQUIRED.")

    if st.button("Publish assigned model to shared geometry register", type="primary",
                 disabled=not (geometry_valid and assignment_valid)):
        try:
            published_model = build_canonical_handoff(
                joints_df.to_dict("records"),
                members_df.to_dict("records"),
                profiles_df.to_dict("records"),
                st.session_state.get("main_structure_model_source", "USER MODEL"),
                st.session_state.get("main_structure_model_metadata", {}),
            )
            st.session_state["geometry_joints"] = pd.DataFrame(published_model["joints"])
            st.session_state["geometry_members"] = pd.DataFrame(published_model["members"])
            st.session_state["geometry_validation_report"] = published_model["geometry_validation"]
            st.session_state["main_structure_model"] = published_model
            st.success("Assigned model published to shared Geometry Builder session and canonical FEM handoff record.")
        except ValueError as exc:
            st.error(f"Model publication blocked: {exc}")

    payload = {
        "schema_version": "2.1", "record_type": "main_structure_model",
        "model_source": st.session_state.get("main_structure_model_source"),
        "joints": legacy_joints, "members": legacy_members,
        "profile_catalog": profiles_df.to_dict("records"),
        "model_metadata": st.session_state.get("main_structure_model_metadata", {}),
        "geometry_validation": geometry_report, "assignment_validation": assignment_check,
        "fem_handoff": {"node_identity": "joint_id", "member_connectivity": ["start_joint", "end_joint"],
            "section_profile": "profile_id + section dimensions", "material": "material_grade + material_properties",
            "local_axes": ["local_y_reference", "section_roll_deg"],
            "end_connections": ["start_connection_type", "end_connection_type"],
            "status": "INPUTS_ASSIGNED_NOT_SOLVED"},
        "engineering_status": "REVIEW REQUIRED",
    }
    st.download_button("Export canonical assigned model JSON", serialize_canonical_model(payload).encode("utf-8"),
        "main_structure_assigned_model.json", "application/json")
