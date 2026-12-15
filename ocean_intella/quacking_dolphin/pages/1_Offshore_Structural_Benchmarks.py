"""Interactive reference-only offshore structural benchmark page."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engineering_validation.benchmarks.fixed_leg_reference_case import evaluate_fixed_leg_reference_case
from engineering_validation.benchmarks.fixed_leg_load_assembly_audit import audit_member_load_table
from engineering_validation.benchmarks.fixed_leg_jacket_beam_loads import evaluate_fixed_leg_jacket_beam_loads
from engineering_validation.benchmarks.tubular_member_mesh import hollow_tube_mesh
from engineering_validation.benchmarks.tubular_joint_solid import build_watertight_tubular_joint
from engineering_validation.connection_geometry_3d import (
    place_connection_geometry_3d,
)
from engineering_validation.benchmarks.jackup_independent_spectral_benchmark import (
    independent_jackup_finite_depth_benchmark,
)
from engineering_validation.standards_registry import METHODS, list_standards, resolve_design_basis

st.set_page_config(page_title="Offshore Structural Benchmarks", page_icon="🌊", layout="wide")
st.title("Offshore Structural Reference Benchmarks")
st.caption("ILLUSTRATIVE ONLY · Independent Morison and spectral benchmarks · Not project design or approval")

st.subheader("Project design basis register")
_catalog = list_standards()
basis_cols = st.columns(4)
with basis_cols[0]:
    _code = st.selectbox("Governing standard", [x["code"] for x in _catalog], index=[x["code"] for x in _catalog].index("API RP 2A-LRFD"), key="benchmark_code")
with basis_cols[1]:
    _method_options = ["LRFD"] if _code == "API RP 2A-LRFD" else (["WSD"] if _code == "API RP 2A-WSD" else list(METHODS))
    _method = st.selectbox("Design method", _method_options, index=0, key="benchmark_method")
with basis_cols[2]:
    _edition = st.text_input("Adopted edition / year", key="benchmark_edition")
with basis_cols[3]:
    _jurisdiction = st.text_input("Jurisdiction / authority", key="benchmark_jurisdiction")
_project_basis = resolve_design_basis(_code, _method, _edition, _jurisdiction)
st.info(f"Default project basis: {_code} / {_method}. Select API RP 2A-WSD to switch to the WSD basis. This page computes hydrodynamic loads and spectral reference quantities; it does not yet apply API load combinations or member resistance provisions.")

fixed_tab, jackup_tab = st.tabs(["Fixed-leg jacket", "Jack-up finite-depth scenarios"])

with fixed_tab:
    st.subheader("Four-leg jacket — member-wise Morison loads")
    st.warning("All default geometry, wave and hydrodynamic coefficients are demonstration assumptions. Replace with approved project inputs before engineering use.")
    c1, c2, c3 = st.columns(3)
    with c1:
        depth = st.number_input("Water depth (m)", min_value=5.0, max_value=300.0, value=61.0, step=1.0)
        height = st.number_input("Regular wave height (m)", min_value=0.1, max_value=30.0, value=11.6, step=0.1)
        period = st.number_input("Wave period (s)", min_value=2.0, max_value=30.0, value=15.4, step=0.1)
    with c2:
        spacing = st.number_input("Leg spacing (m)", min_value=5.0, max_value=100.0, value=30.0, step=1.0)
        bays = st.number_input("Number of bays", min_value=1, max_value=8, value=3, step=1)
        leg_d = st.number_input("Leg diameter (m)", min_value=0.2, max_value=8.0, value=1.8, step=0.1)
    with c3:
        brace_d = st.number_input("Brace diameter (m)", min_value=0.1, max_value=5.0, value=0.9, step=0.1)
        cd = st.number_input("Drag coefficient Cd", min_value=0.0, max_value=5.0, value=1.0, step=0.1)
        cm = st.number_input("Inertia coefficient Cm", min_value=0.0, max_value=5.0, value=2.0, step=0.1)
    phase_label = st.selectbox("Wave phase", ["Crest (maximum horizontal velocity)", "Quarter-period (maximum horizontal acceleration)"])
    phase = "crest" if phase_label.startswith("Crest") else "quarter_period"
    wall_ratio = st.slider("Visual tube wall thickness / outer diameter", min_value=0.02, max_value=0.20, value=0.08, step=0.01, help="Display assumption only. Replace with approved section wall thickness for a project model.")
    density = st.number_input("Seawater density (kg/m³)", min_value=900.0, max_value=1200.0, value=1031.0, step=1.0)
    current = st.number_input("Uniform current speed (m/s)", min_value=0.0, max_value=5.0, value=0.0, step=0.1)
    if st.button("Calculate fixed-leg member loads", type="primary"):
        try:
            result = evaluate_fixed_leg_reference_case(
                water_depth_m=depth, wave_height_m=height, wave_period_s=period,
                leg_spacing_m=spacing, bay_count=int(bays), leg_diameter_m=leg_d,
                brace_diameter_m=brace_d, cd=cd, cm=cm, rho_kg_m3=density,
                phase=phase, current_velocity_m_s=current,
            )
            beam_result = evaluate_fixed_leg_jacket_beam_loads(
                result["model"], wave_height_m=height, wave_period_s=period,
                cd=cd, cm=cm, rho_kg_m3=density, phase=phase,
                current_velocity_m_s=current,
            )
            result["design_basis_register"] = _project_basis
            result["design_basis_status"] = "CATALOG_ONLY — no structural code checks applied"
            st.session_state["fixed_leg_reference_result"] = result
            st.session_state["fixed_leg_beam_load_result"] = beam_result
        except Exception as exc:
            st.error(f"Calculation failed: {exc}")
    result = st.session_state.get("fixed_leg_reference_result")
    if result:
        g = result["global_resultant"]
        st.markdown("#### Global hydrodynamic load resultant")
        cols = st.columns(3)
        cols[0].metric("Resultant force", f'{g["force_magnitude_N"]/1e6:.4f} MN')
        cols[1].metric("Moment about seabed origin", f'{g["moment_magnitude_Nm"]/1e6:.4f} MN·m')
        cols[2].metric("Endpoint force closure", f'{g["endpoint_force_conservation_residual_N"]:.3e} N')
        st.json(result["global_resultant"])
        screening = result["wave_screening"]
        st.markdown("#### Dimensionless wave screening")
        s1, s2, s3 = st.columns(3)
        s1.metric("H / h", f'{screening["relative_wave_height_H_over_h"]:.4f}')
        s2.metric("H / L", f'{screening["wave_steepness_H_over_L"]:.5f}')
        s3.metric("k h", f'{screening["relative_depth_kh"]:.4f}')
        st.caption(
            "Screening indicators only—not a pass/fail test of Airy linear-wave "
            "validity or wave breaking. Confirm wave theory suitability separately."
        )
        df = pd.DataFrame(result["member_loads"])
        st.markdown("#### 3D jacket reference geometry")
        model = result["model"]
        node_map = {n.id: n for n in model.nodes}
        fig = go.Figure()
        # Interactive conceptual connection overlay at a selected 3D jacket node.
        # Symbols are intentionally schematic and do not represent fabricated details.
        node_ids = [node.id for node in model.nodes]
        def _sync_joint_selector_to_connection_context():
            joint_id = st.session_state.get("jacket_3d_selected_joint")
            if joint_id in node_map:
                joint_node = node_map[joint_id]
                st.session_state["connection_context_joint_id"] = joint_id
                st.session_state["connection_context_joint_xyz_m"] = [
                    float(joint_node.x), float(joint_node.y), float(joint_node.z)
                ]
                st.session_state["connection_context_member_data"] = [
                    {
                        "member_id": member.id, "kind": member.kind,
                        "diameter_m": float(member.diameter_m),
                        "start_node": member.start, "end_node": member.end,
                    }
                    for member in model.members
                    if member.start == joint_id or member.end == joint_id
                ]
                st.session_state["connection_context_member_ids"] = [
                    item["member_id"] for item in st.session_state["connection_context_member_data"]
                ]
        connection_col1, connection_col2 = st.columns(2)
        with connection_col1:
            selected_joint_id = st.selectbox(
                "Select 3D connection / joint",
                node_ids,
                key="jacket_3d_selected_joint",
                on_change=_sync_joint_selector_to_connection_context,
            )
        with connection_col2:
            selected_connection_type = st.selectbox(
                "Connection visualization",
                ["Bolted connection", "Welded fixed connection"],
                key="jacket_3d_connection_type",
            )
        selected_node = node_map[selected_joint_id]
        st.session_state["connection_context_type"] = (
            "BOLTED" if selected_connection_type == "Bolted connection" else "WELDED_FIXED"
        )
        if not st.session_state.get("connection_context_joint_id"):
            _sync_joint_selector_to_connection_context()
        connected_members = [
            member for member in model.members
            if member.start == selected_joint_id or member.end == selected_joint_id
        ]
        local_diameter = max((member.diameter_m for member in connected_members), default=leg_d)
        symbol_radius = max(local_diameter * 0.72, 0.25)
        st.info(
            f"Selected joint: {selected_joint_id} · connected members: "
            f"{len(connected_members)} · largest connected member OD: {local_diameter:.3f} m. "
            "A saved detail from the Connection Detail workbench is overlaid when its joint ID matches."
        )
        # Build a trimmed tubular joint mesh for the selected connected members.
        joint_member_inputs = []
        for member in connected_members:
            a_node, b_node = node_map[member.start], node_map[member.end]
            joint_member_inputs.append({
                "member_id": member.id, "kind": member.kind,
                "start_xyz_m": (a_node.x, a_node.y, a_node.z),
                "end_xyz_m": (b_node.x, b_node.y, b_node.z),
                "diameter_m": float(member.diameter_m),
                "wall_thickness_m": float(member.diameter_m * wall_ratio),
            })
        bevel_cols = st.columns(3)
        with bevel_cols[0]:
            bevel_angle_input = st.number_input(
                "Brace bevel angle (deg)", min_value=15.0, max_value=70.0,
                value=35.0, step=1.0, key="tubular_bevel_angle_deg",
            )
        with bevel_cols[1]:
            root_face_input_mm = st.number_input(
                "Root face (mm)", min_value=0.0, max_value=20.0,
                value=2.0, step=0.5, key="tubular_root_face_mm",
            )
        with bevel_cols[2]:
            root_gap_input_mm = st.number_input(
                "Root gap (mm)", min_value=0.0, max_value=20.0,
                value=3.0, step=0.5, key="tubular_root_gap_mm",
            )
        tubular_detail = None
        try:
            if len(joint_member_inputs) >= 2:
                tubular_detail = build_watertight_tubular_joint(
                    (selected_node.x, selected_node.y, selected_node.z),
                    joint_member_inputs, bevel_angle_deg=float(bevel_angle_input),
                    circumferential_sections=96,
                    root_face_m=float(root_face_input_mm) / 1000.0,
                    root_gap_m=float(root_gap_input_mm) / 1000.0,
                )
                st.warning(
                    "Brace solids include a saddle-following single-bevel cut with the selected root face "
                    "and root gap. The OpenSCAD CSG reference is available for independent Boolean-engine "
                    "rendering. Geometry validation does not approve weld procedure or fabrication."
                )
        except (ValueError, ArithmeticError) as exc:
            st.error(f"Could not build trimmed tubular joint mesh: {exc}")

        member_colors = {"LEG": "#2563eb", "HORIZONTAL": "#16a34a", "DIAGONAL": "#d97706"}
        legend_seen = set()
        for member in model.members:
            a, b = node_map[member.start], node_map[member.end]
            trimmed = None
            if tubular_detail:
                trimmed = next((item for item in tubular_detail["member_solids"]
                                if item["member_id"] == member.id), None)
            if trimmed:
                vertices = trimmed["vertices_xyz_m"]
                faces = trimmed["faces"]
                mx, my, mz = ([point[i] for point in vertices] for i in range(3))
                mi, mj, mk = ([face[i] for face in faces] for i in range(3))
            else:
                mesh = hollow_tube_mesh(
                    [a.x, a.y, a.z], [b.x, b.y, b.z],
                    member.diameter_m, member.diameter_m * wall_ratio,
                    circumferential_segments=20,
                )
                mx, my, mz = mesh["x"], mesh["y"], mesh["z"]
                mi, mj, mk = mesh["i"], mesh["j"], mesh["k"]
            show_legend = member.kind not in legend_seen
            legend_seen.add(member.kind)
            fig.add_trace(go.Mesh3d(
                x=mx, y=my, z=mz,
                i=mi, j=mj, k=mk,
                color=member_colors[member.kind], opacity=0.96,
                flatshading=True, name=member.kind,
                legendgroup=member.kind, showlegend=show_legend,
                lighting={"ambient": 0.42, "diffuse": 0.78, "specular": 0.35,
                          "roughness": 0.55, "fresnel": 0.12},
                lightposition={"x": 100, "y": 150, "z": 250},
                hovertemplate=(
                    f"{member.id}<br>Type: {member.kind}"
                    f"<br>Outer Ø: {member.diameter_m:.3f} m"
                    f"<br>Visual wall: {member.diameter_m * wall_ratio:.3f} m"
                    "<extra></extra>"
                ),
            ))
        if tubular_detail:
            st.markdown("#### Watertight solid and independent geometry checks")
            solid_rows = [{
                "member_id": item["member_id"],
                "watertight": item["is_watertight"],
                "winding_consistent": item["is_winding_consistent"],
                "volume_m3": item["volume_m3"],
                "trimmed_against_chord": item["trimmed_against_chord"],
            } for item in tubular_detail["member_solids"]]
            st.dataframe(pd.DataFrame(solid_rows), use_container_width=True, hide_index=True)
            saddle_rows = tubular_detail["independent_saddle_checks"]
            if saddle_rows:
                st.caption("Saddle validation — independent quadratic cylinder intersection vs. chord-cylinder surface residual.")
                st.dataframe(pd.DataFrame(saddle_rows), use_container_width=True, hide_index=True)
            bevel_rows = [{
                "member_id": item["member_id"],
                "bevel_angle_deg": item["bevel_angle_deg"],
                "wall_thickness_m": item["wall_thickness_m"],
                "root_face_m": item["root_face_m"],
                "root_gap_m": item["root_gap_m"],
                "bevel_run_m": item["bevel_run_m"],
                "bevel_cutter_watertight": item["bevel_cutter_is_watertight"],
                "reference_residual_m": item["absolute_residual_m"],
                "CAD_reference": item["cad_reference_engine"],
                "validation_status": item["validation_status"],
            } for item in tubular_detail["independent_bevel_checks"]]
            st.caption(
                "Actual bevel surface is cut into the branch solid. Root face and root gap are explicit inputs; "
                "bevel-angle geometry is still a nominal single-bevel preparation, not a qualified WPS detail."
            )
            st.dataframe(pd.DataFrame(bevel_rows), use_container_width=True, hide_index=True)
            st.caption(
                f"Geometry checks: {tubular_detail['geometry_validation_status']} · "
                f"Chord: {tubular_detail['chord_member_id']} · "
                f"Design: {tubular_detail['design_status']}"
            )
            st.download_button(
                "Download independent OpenSCAD CSG reference",
                tubular_detail["openscad_reference_scad"].encode("utf-8"),
                "tubular_joint_independent_reference.scad",
                "text/plain",
                help="Open this file in OpenSCAD and render an independent CSG mesh for comparison.",
            )
            st.caption(
                f"Bevel angle {bevel_angle_input:.1f}° · root face {root_face_input_mm:.1f} mm · "
                f"root gap {root_gap_input_mm:.1f} mm. All design status remains REVIEW REQUIRED."
            )

        # Render the saved connection-workbench geometry at this selected jacket joint.
        # The local plate normal is aligned to the largest connected member axis.
        saved_geometry = st.session_state.get("connection_context_geometry")
        saved_joint_id = st.session_state.get("connection_context_geometry_joint_id")
        geometry_is_linked = bool(saved_geometry) and saved_joint_id == selected_joint_id
        if geometry_is_linked and connected_members and not tubular_detail:
            primary_member = max(connected_members, key=lambda member: member.diameter_m)
            other_node_id = (
                primary_member.end if primary_member.start == selected_joint_id
                else primary_member.start
            )
            other_node = node_map[other_node_id]
            member_axis = (
                other_node.x - selected_node.x,
                other_node.y - selected_node.y,
                other_node.z - selected_node.z,
            )
            placed = place_connection_geometry_3d(
                saved_geometry,
                (selected_node.x, selected_node.y, selected_node.z),
                member_axis,
            )
            plate_vertices = placed["plate_vertices_m"]
            plate_faces = [
                (0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
                (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
                (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
            ]
            fig.add_trace(go.Mesh3d(
                x=[p[0] for p in plate_vertices],
                y=[p[1] for p in plate_vertices],
                z=[p[2] for p in plate_vertices],
                i=[face[0] for face in plate_faces],
                j=[face[1] for face in plate_faces],
                k=[face[2] for face in plate_faces],
                color="#94a3b8", opacity=0.88, name="Parametric connection plate",
                hovertemplate=(
                    f"{saved_geometry['connection_type']} plate · "
                    f"{saved_geometry['plate']['width_mm']:.0f} × "
                    f"{saved_geometry['plate']['height_mm']:.0f} × "
                    f"{saved_geometry['plate']['thickness_mm']:.1f} mm"
                    "<extra></extra>"
                ),
            ))
            if saved_geometry["connection_type"] == "BOLTED":
                for index, ends in enumerate(placed["bolt_shank_ends_m"], start=1):
                    fig.add_trace(go.Scatter3d(
                        x=[ends[0][0], ends[1][0]],
                        y=[ends[0][1], ends[1][1]],
                        z=[ends[0][2], ends[1][2]],
                        mode="lines", line={"color": "#eab308", "width": 8},
                        name="Bolts" if index == 1 else None,
                        showlegend=(index == 1),
                        hovertemplate=f"Bolt {index} · Ø{saved_geometry['bolt_diameter_mm']:.1f} mm<extra></extra>",
                    ))
            else:
                for index, path_xyz in enumerate(placed["weld_paths_m"], start=1):
                    fig.add_trace(go.Scatter3d(
                        x=[p[0] for p in path_xyz], y=[p[1] for p in path_xyz],
                        z=[p[2] for p in path_xyz], mode="lines",
                        line={"color": "#f97316", "width": max(5, saved_geometry["weld_leg_mm"])},
                        name="Weld bead path" if index == 1 else None,
                        showlegend=(index == 1),
                        hovertemplate=f"Weld path {index} · leg {saved_geometry['weld_leg_mm']:.1f} mm<extra></extra>",
                    ))
            st.info(
                "The selected joint displays watertight Boolean-trimmed branch solids. Independent saddle "
                "and planar bevel-dimension checks are listed above. The chord is retained as an uncut hollow "
                "member; bevel groove, root face/gap and weld preparation are not modeled."
            )
        else:
            # No saved detail exists for this joint yet: retain a location-only marker.
            ring_angles = [2.0 * 3.141592653589793 * i / 48 for i in range(49)]
            ring_x = [selected_node.x + symbol_radius * __import__("math").cos(a) for a in ring_angles]
            ring_y = [selected_node.y + symbol_radius * __import__("math").sin(a) for a in ring_angles]
            ring_z = [selected_node.z for _ in ring_angles]
            fig.add_trace(go.Scatter3d(
                x=ring_x, y=ring_y, z=ring_z, mode="lines",
                line={"color": "#facc15", "width": 7},
                name="Joint location marker",
                hovertemplate="No saved detail geometry for this joint<extra></extra>",
            ))
        fig.add_trace(go.Scatter3d(
            x=[selected_node.x], y=[selected_node.y], z=[selected_node.z],
            mode="markers+text", name="Selected connection",
            text=[selected_joint_id], textposition="top center",
            marker={"size": 10, "color": "#ef4444", "symbol": "diamond",
                    "line": {"width": 2, "color": "#ffffff"}},
            hovertemplate=f"Selected joint: {selected_joint_id}<extra></extra>",
        ))
        fig.update_layout(
            height=760,
            scene={"xaxis_title": "X (m)", "yaxis_title": "Y (m)",
                   "zaxis_title": "Z (m)", "aspectmode": "data",
                   "camera": {"eye": {"x": 1.65, "y": 1.65, "z": 1.25}},
                   "xaxis": {"showbackground": True, "backgroundcolor": "rgba(220,230,240,0.12)"},
                   "yaxis": {"showbackground": True, "backgroundcolor": "rgba(220,230,240,0.12)"},
                   "zaxis": {"showbackground": True, "backgroundcolor": "rgba(220,230,240,0.12)"}},
            margin={"l": 0, "r": 0, "t": 10, "b": 0},
            legend_title="Structural member",
        )
        # Click a joint marker to pass its identity and connected members to the
        # dedicated connection workbench. Plotly point selection triggers rerun.
        joint_trace = go.Scatter3d(
            x=[node.x for node in model.nodes],
            y=[node.y for node in model.nodes],
            z=[node.z for node in model.nodes],
            mode="markers", name="Selectable joints",
            customdata=[[node.id] for node in model.nodes],
            marker={"size": 6, "color": "#e5e7eb",
                    "line": {"width": 1, "color": "#334155"}},
            hovertemplate="Joint %{customdata[0]}<br>Click to select<extra></extra>",
        )
        fig.add_trace(joint_trace)
        plot_event = st.plotly_chart(
            fig, use_container_width=True, key="jacket_joint_selection_plot",
            on_select="rerun", selection_mode="points",
        )
        selected_points = (
            plot_event.selection.points
            if plot_event and hasattr(plot_event, "selection") else []
        )
        if selected_points:
            point = selected_points[-1]
            custom = point.get("customdata")
            if custom:
                chosen_joint = custom[0] if isinstance(custom, (list, tuple)) else custom
                st.session_state["connection_context_joint_id"] = str(chosen_joint)
                chosen_node = node_map[str(chosen_joint)]
                st.session_state["connection_context_joint_xyz_m"] = [
                    float(chosen_node.x), float(chosen_node.y), float(chosen_node.z)
                ]
                st.session_state["connection_context_member_ids"] = [
                    member.id for member in model.members
                    if member.start == str(chosen_joint) or member.end == str(chosen_joint)
                ]
                st.session_state["connection_context_member_data"] = [
                    {
                        "member_id": member.id, "kind": member.kind,
                        "diameter_m": float(member.diameter_m),
                        "start_node": member.start, "end_node": member.end,
                    }
                    for member in model.members
                    if member.start == str(chosen_joint) or member.end == str(chosen_joint)
                ]
                st.success(
                    f"Joint {chosen_joint} selected. "
                    f"{len(st.session_state['connection_context_member_ids'])} connected members "
                    "have been passed to the connection workbench."
                )
        if st.session_state.get("connection_context_joint_id"):
            st.page_link(
                "pages/6_Connection_Detail_And_Joint_Design.py",
                label="Open selected joint in Connection Detail & Joint Design",
                icon="🔩",
            )
        st.caption(f"3D hollow tubular profile: {len(model.members)} members rendered as shaded meshes. Display wall thickness = {wall_ratio:.0%} of outer diameter (visual assumption only; not a section specification). Rotate, zoom, and hover over members and connection symbols to inspect them.")
        st.markdown("#### Selected connection detail — linked 3D geometry")
        if geometry_is_linked:
            st.write(
                f"Linked {saved_geometry['connection_type']} detail is displayed at joint "
                f"{selected_joint_id}. Plate dimensions, bolt positions or weld path are reused "
                "from the Connection Detail workbench inputs."
            )
        else:
            st.write(
                "No saved parametric connection detail exists for this joint yet. "
                "Open the Connection Detail workbench, enter the joint dimensions, and return here "
                "to overlay the saved detail."
            )
        st.warning(
            "The branch solid now includes a nominal saddle-following bevel cut, root face and root gap. "
            "The chord remains uncut. OpenSCAD CSG is provided for independent Boolean-engine comparison, "
            "but no OpenSCAD render comparison has yet been executed by CI. Actual section schedules, fit-up "
            "tolerances, backing, WPS/PQR, weld capacity, fatigue and API RP 2A tubular-joint resistance "
            "remain unvalidated. All results remain REVIEW REQUIRED."
        )
        st.markdown("#### Member-by-member load table")
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download member load CSV", df.to_csv(index=False).encode("utf-8"), "fixed_leg_member_loads_illustrative.csv", "text/csv")
        st.bar_chart(df.set_index("member_id")["force_magnitude_N"])
        st.caption("The force/moment columns are hydrodynamic resultants about the stated origin. The endpoint-force interpolation above is not used as a substitute for beam-end moments.")

        beam_result = st.session_state.get("fixed_leg_beam_load_result")
        if beam_result:
            st.markdown("#### Consistent 3D beam-load projection — all jacket members")
            st.warning(
                "This is external load-vector projection and equilibrium accounting only. "
                "It does not solve stiffness, restraints, reactions, stresses, fatigue, "
                "or code checks. The reference jacket remains illustrative."
            )
            equilibrium = beam_result["global_equilibrium"]
            status = beam_result["load_projection_status"]
            if status == "PASS":
                st.success("Global load projection equilibrium: PASS")
            else:
                st.error("Global load projection equilibrium: REVIEW REQUIRED")
            b1, b2, b3 = st.columns(3)
            b1.metric("Member vectors", f'{beam_result["member_count"]} × 12 DOF')
            b2.metric("Global force residual", f'{equilibrium["force_residual_norm_N"]:.3e} N')
            b3.metric("Global moment residual", f'{equilibrium["moment_residual_norm_Nm"]:.3e} N·m')
            st.caption(
                "Member-level relative residual maxima — force: "
                f'{beam_result["maximum_member_force_relative_residual"]:.3e}; '
                "moment: "
                f'{beam_result["maximum_member_moment_relative_residual"]:.3e}; '
                f'tolerance: {beam_result["load_projection_tolerance_relative"]:.1e}.'
            )
            st.json({
                "direct_distributed_resultant": beam_result["direct_distributed_resultant"],
                "assembled_nodal_resultant": beam_result["assembled_nodal_resultant"],
                "global_equilibrium": equilibrium,
                "formulation": beam_result["formulation"],
                "scope": beam_result["scope"],
            })
            beam_rows = []
            for row in beam_result["member_rows"]:
                vector = beam_result["member_load_vectors_global"][row["member_id"]]
                dof_labels = (
                    "Fx_start_N", "Fy_start_N", "Fz_start_N",
                    "Mx_start_Nm", "My_start_Nm", "Mz_start_Nm",
                    "Fx_end_N", "Fy_end_N", "Fz_end_N",
                    "Mx_end_Nm", "My_end_Nm", "Mz_end_Nm",
                )
                beam_rows.append({
                    **row,
                    **{label: float(value) for label, value in zip(dof_labels, vector)},
                    "global_beam_vector_norm": float((vector @ vector) ** 0.5),
                })
            beam_df = pd.DataFrame(beam_rows)
            st.markdown("#### Member-level projection diagnostics")
            st.dataframe(beam_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download beam projection diagnostics CSV",
                beam_df.to_csv(index=False).encode("utf-8"),
                "fixed_leg_beam_projection_diagnostics_illustrative.csv",
                "text/csv",
            )
            nodal_rows = []
            for node_id, values in beam_result["nodal_loads_global"].items():
                nodal_rows.append({
                    "node_id": node_id,
                    "Fx_N": values[0], "Fy_N": values[1], "Fz_N": values[2],
                    "Mx_Nm": values[3], "My_Nm": values[4], "Mz_Nm": values[5],
                })
            nodal_df = pd.DataFrame(nodal_rows)
            st.markdown("#### Assembled global nodal loads")
            st.dataframe(nodal_df, use_container_width=True, hide_index=True)
            st.download_button(
                "Download assembled nodal loads CSV",
                nodal_df.to_csv(index=False).encode("utf-8"),
                "fixed_leg_assembled_nodal_loads_illustrative.csv",
                "text/csv",
            )

with jackup_tab:
    st.subheader("Jack-up — finite-depth spectral sensitivity")
    st.warning("The jack-up notebook does not provide a substantiated operating water depth. These are selectable scenario depths, not inferred project conditions.")
    hs = st.number_input("PM spectrum Hs parameter (m)", min_value=1.0, max_value=40.0, value=15.0, step=0.5)
    depths = st.multiselect("Scenario water depths (m)", [15.0, 30.0, 45.0, 60.0, 75.0, 90.0, 120.0], default=[30.0, 60.0, 90.0])
    if st.button("Run jack-up depth sensitivity", type="primary"):
        if not depths:
            st.error("Select at least one scenario depth.")
        else:
            rows = []
            for h_m in depths:
                h_ft = h_m * 3.280839895
                out = independent_jackup_finite_depth_benchmark(water_depth_ft=h_ft, hs_parameter_m=hs)
                rows.append({"water_depth_m": h_m, "water_depth_ft": h_ft,
                             "sigma_x_ft": out["sigma_x_ft"],
                             "three_sigma_x_ft": out["three_sigma_x_ft"],
                             "wave_number_min_ft_inv": out["wave_number_min_ft_inv"],
                             "wave_number_max_ft_inv": out["wave_number_max_ft_inv"],
                             "dispersion_max_abs_residual": out["dispersion_max_abs_residual"]})
            st.session_state["jackup_depth_scenarios"] = rows
    rows = st.session_state.get("jackup_depth_scenarios")
    if rows:
        jdf = pd.DataFrame(rows)
        st.dataframe(jdf, use_container_width=True, hide_index=True)
        st.line_chart(jdf.set_index("water_depth_m")[["sigma_x_ft", "three_sigma_x_ft"]])
        st.download_button("Download jack-up scenario CSV", jdf.to_csv(index=False).encode("utf-8"), "jackup_depth_sensitivity_illustrative.csv", "text/csv")
        st.caption("Spectral displacement estimates inherit the documented PM and SDOF assumptions. They are not a jack-up structural response certification or project prediction.")
