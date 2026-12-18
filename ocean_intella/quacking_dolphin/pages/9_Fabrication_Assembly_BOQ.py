"""Fabrication assembly breakdown and preliminary BOQ workspace."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engineering_validation.geometry.assembly_drawing_svg import generate_subassembly_arrangement_svg
from engineering_validation.geometry.fabrication_jacket_rules import suggest_jacket_assemblies
from engineering_validation.geometry.member_section_display import member_section_mesh
from engineering_validation.geometry.fabrication_assembly import (
    generate_preliminary_boq,
    suggest_assemblies_by_elevation_and_type,
)
from engineering_validation.geometry.fabrication_boq_xlsx import build_preliminary_boq_xlsx
from engineering_validation.geometry.tubular_joint_geometry import build_tubular_joint_geometry
from engineering_validation.geometry.tubular_joint_convergence import build_tubular_joint_mesh_convergence
from engineering_validation.geometry.member_connection_detail_drawings import (
    build_connection_detail_readiness,
    generate_connection_review_svg,
    generate_member_detail_svg,
)
from engineering_validation.geometry.fabrication_boq_state import (
    canonical_fabrication_model_signature,
    invalidate_fabrication_boq,
    invalidate_stale_fabrication_boq,
)

st.title("Sub-Assembly & Fabrication BOQ")
st.caption("CANONICAL MODEL LINK · ASSEMBLY BREAKDOWN · PRELIMINARY MATERIAL TAKE-OFF")

joints_df = st.session_state.get("main_structure_joints")
members_df = st.session_state.get("main_structure_members")
profiles_df = st.session_state.get("main_structure_profiles")

# The fabrication workspace must also consume the published canonical handoff.
# Navigating through FEM or another page must not make a valid published model
# disappear merely because the editable builder draft is not the active source.
published_model = st.session_state.get("main_structure_model")
if isinstance(published_model, dict):
    if joints_df is None or getattr(joints_df, "empty", True):
        published_joints = published_model.get("joints") or []
        if published_joints:
            joints_df = pd.DataFrame(published_joints)
    if members_df is None or getattr(members_df, "empty", True):
        published_members = published_model.get("members") or []
        if published_members:
            members_df = pd.DataFrame(published_members)
    if profiles_df is None or getattr(profiles_df, "empty", True):
        published_profiles = published_model.get("profile_catalog") or published_model.get("profiles") or []
        if published_profiles:
            profiles_df = pd.DataFrame(published_profiles)

# Last-resort shared Geometry Builder register for legacy handoff records.
if joints_df is None or getattr(joints_df, "empty", True):
    shared_joints = st.session_state.get("geometry_joints")
    if shared_joints is not None and not getattr(shared_joints, "empty", True):
        joints_df = shared_joints
if members_df is None or getattr(members_df, "empty", True):
    shared_members = st.session_state.get("geometry_members")
    if shared_members is not None and not getattr(shared_members, "empty", True):
        members_df = shared_members

if joints_df is None or members_df is None or joints_df.empty or members_df.empty:
    st.warning("Belum ada canonical structure model pada session ini. Buat atau import model di Main Structure Model Builder terlebih dahulu.")
    st.stop()

joints = joints_df.to_dict("records")
members = members_df.to_dict("records")
profiles = profiles_df.to_dict("records") if profiles_df is not None else []
member_ids = [str(row["member_id"]) for row in members]

source_model_signature = canonical_fabrication_model_signature(joints, members, profiles)
invalidate_stale_fabrication_boq(st.session_state, source_model_signature)


st.subheader("1 · Source structure")
c1, c2, c3 = st.columns(3)
c1.metric("Nodes", len(joints))
c2.metric("Members", len(members))
c3.metric("Profiles", len(profiles))
st.info("Assembly breakdown bekerja pada canonical model aktif. Member ID dan konektivitas sumber tidak diubah.")
if st.session_state.pop("fabrication_stale_model_notice", False):
    st.warning("Model sumber berubah sejak BOQ terakhir dibuat. Hasil BOQ lama telah diinvalisasi; periksa kembali pembagian assembly sebelum menghitung ulang.")

if "fabrication_assemblies" not in st.session_state:
    st.session_state["fabrication_assemblies"] = []
if "fabrication_assignments" not in st.session_state:
    st.session_state["fabrication_assignments"] = {}
if "fabrication_assignment_revision" not in st.session_state:
    st.session_state["fabrication_assignment_revision"] = 0


def _add_assembly():
    assembly_id = st.session_state.get("fab_new_assembly_id", "").strip()
    name = st.session_state.get("fab_new_assembly_name", "").strip()
    sequence = int(st.session_state.get("fab_new_assembly_sequence", 0))
    existing = {str(row["assembly_id"]) for row in st.session_state["fabrication_assemblies"]}
    if not assembly_id or not name:
        st.session_state["fab_form_error"] = "Assembly ID dan nama wajib diisi."
    elif assembly_id in existing:
        st.session_state["fab_form_error"] = f"Assembly ID {assembly_id} sudah digunakan."
    else:
        st.session_state["fabrication_assemblies"].append(
            {"assembly_id": assembly_id, "name": name, "sequence": sequence}
        )
        st.session_state["fab_form_error"] = ""
        invalidate_fabrication_boq(st.session_state)


def _invalidate_boq_on_assignment_edit():
    invalidate_fabrication_boq(st.session_state)


st.subheader("2 · Automatic assembly suggestion")
st.caption("Suggestion uses member type and midpoint elevation. It does not optimize transport weight, lifting capacity, weld access, or fabrication sequence.")
band_count = st.number_input(
    "Number of elevation bands",
    min_value=1, max_value=20, value=3, step=1,
    key="fab_auto_elevation_bands",
)
if st.button("Generate automatic breakdown suggestion", key="fab_suggest_breakdown"):
    try:
        st.session_state["fabrication_suggestion"] = suggest_assemblies_by_elevation_and_type(
            joints, members, elevation_bands=int(band_count)
        )
        st.session_state["fabrication_suggestion_error"] = ""
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        st.session_state["fabrication_suggestion_error"] = str(exc)
        st.session_state["fabrication_suggestion"] = None
if st.session_state.get("fabrication_suggestion_error"):
    st.error(st.session_state["fabrication_suggestion_error"])
suggestion = st.session_state.get("fabrication_suggestion")
if suggestion:
    st.dataframe(pd.DataFrame(suggestion["assemblies"]), use_container_width=True, hide_index=True)
    st.caption(f'{len(suggestion["assignments"])} source members assigned by suggestion.')
    if st.button("Apply suggested breakdown (replace current assignments)", key="fab_apply_suggestion"):
        st.session_state["fabrication_assemblies"] = suggestion["assemblies"]
        st.session_state["fabrication_assignments"] = suggestion["assignments"]
        invalidate_fabrication_boq(st.session_state)
        st.session_state["fabrication_assignment_revision"] += 1
        st.success("Suggested breakdown applied. Review and edit every assignment below.")
        st.rerun()

st.subheader("2A · Jacket leg / face / elevation breakdown")
st.caption("Geometry-assisted suggestion identifies corner legs and members on the four plan-extreme jacket faces. Complete source members are never split automatically.")
jacket_bands = st.number_input(
    "Jacket elevation bands",
    min_value=1, max_value=20, value=3, step=1,
    key="fab_jacket_elevation_bands",
)
if st.button("Analyse jacket legs, faces & elevation bays", key="fab_suggest_jacket_rules"):
    try:
        st.session_state["fabrication_jacket_suggestion"] = suggest_jacket_assemblies(
            joints, members, elevation_bands=int(jacket_bands)
        )
        st.session_state["fabrication_jacket_suggestion_error"] = ""
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        st.session_state["fabrication_jacket_suggestion_error"] = str(exc)
        st.session_state["fabrication_jacket_suggestion"] = None
if st.session_state.get("fabrication_jacket_suggestion_error"):
    st.error(st.session_state["fabrication_jacket_suggestion_error"])
jacket_suggestion = st.session_state.get("fabrication_jacket_suggestion")
if jacket_suggestion:
    st.dataframe(pd.DataFrame(jacket_suggestion["assemblies"]), use_container_width=True, hide_index=True)
    st.markdown("**Member classification**")
    st.dataframe(pd.DataFrame(jacket_suggestion["member_classification"]), use_container_width=True, hide_index=True)
    if jacket_suggestion["crosses_elevation_band"]:
        st.warning("Members cross elevation-band boundaries but remain whole source members: " + ", ".join(jacket_suggestion["crosses_elevation_band"]))
    if jacket_suggestion["ambiguous_face_member_ids"]:
        st.warning("Members cannot be assigned confidently to one jacket face. Review and manually allocate: " + ", ".join(jacket_suggestion["ambiguous_face_member_ids"]))
    st.info("This is a grouping suggestion based on plan-extreme planes and midpoint elevation. It does not split members at assembly boundaries or define field joints.")
    if st.button("Apply jacket leg / face suggestion (replace current assignments)", key="fab_apply_jacket_suggestion"):
        st.session_state["fabrication_assemblies"] = jacket_suggestion["assemblies"]
        st.session_state["fabrication_assignments"] = jacket_suggestion["assignments"]
        invalidate_fabrication_boq(st.session_state)
        st.session_state["fabrication_assignment_revision"] += 1
        st.rerun()

st.subheader("3 · Define sub-assemblies")
with st.form("fabrication_add_assembly", clear_on_submit=True):
    a1, a2, a3 = st.columns([1, 2, 1])
    with a1:
        st.text_input("Assembly ID", key="fab_new_assembly_id", placeholder="JKT-A01")
    with a2:
        st.text_input("Assembly name", key="fab_new_assembly_name", placeholder="Lower bay east panel")
    with a3:
        st.number_input("Sequence", min_value=0, max_value=9999, value=10, step=10, key="fab_new_assembly_sequence")
    st.form_submit_button("Add assembly", on_click=_add_assembly)

if st.session_state.get("fab_form_error"):
    st.error(st.session_state["fab_form_error"])
assemblies = st.session_state["fabrication_assemblies"]
if assemblies:
    st.dataframe(pd.DataFrame(assemblies), use_container_width=True, hide_index=True)
    if st.button("Clear assembly definitions", key="fab_clear_assemblies"):
        st.session_state["fabrication_assemblies"] = []
        st.session_state["fabrication_assignments"] = {}
        invalidate_fabrication_boq(st.session_state)
        st.session_state["fabrication_assignment_revision"] += 1
        st.rerun()
else:
    st.caption("Belum ada assembly. Tambahkan assembly ID dan nama untuk mulai membagi struktur.")

st.subheader("4 · Assign source members")
if assemblies:
    options = [str(row["assembly_id"]) for row in assemblies]
    orphaned_assignments = sorted(set(st.session_state["fabrication_assignments"]) - set(member_ids))
    if orphaned_assignments:
        st.warning("Assignments refer to members no longer present in the current model: " + ", ".join(orphaned_assignments))
        if st.button("Clear assignments for removed members", key="fab_clear_orphaned_assignments"):
            for orphaned_id in orphaned_assignments:
                st.session_state["fabrication_assignments"].pop(orphaned_id, None)
            invalidate_fabrication_boq(st.session_state)
            st.session_state["fabrication_assignment_revision"] += 1
            st.rerun()
    assignment_rows = [
        {"member_id": mid, "member_type": str(next(m for m in members if str(m["member_id"]) == mid).get("member_type", "")),
         "assembly_id": st.session_state["fabrication_assignments"].get(mid, "")}
        for mid in member_ids
    ]
    edited = st.data_editor(
        pd.DataFrame(assignment_rows),
        use_container_width=True,
        hide_index=True,
        key=f"fabrication_member_assignment_editor_{st.session_state['fabrication_assignment_revision']}",
        on_change=_invalidate_boq_on_assignment_edit,
        disabled=["member_id", "member_type"],
        column_config={
            "assembly_id": st.column_config.SelectboxColumn(
                "Assembly ID", options=[""] + options, required=False,
                help="Leave blank when this member is not yet assigned."
            )
        },
    )
    if st.button("Save member assignments", type="primary", key="fab_save_assignments"):
        st.session_state["fabrication_assignments"] = {
            str(row["member_id"]): str(row["assembly_id"])
            for row in edited.to_dict("records") if str(row.get("assembly_id", "")).strip()
        }
        invalidate_fabrication_boq(st.session_state)
        st.session_state["fabrication_assignment_revision"] += 1
        st.success(f"Saved assignments for {len(st.session_state['fabrication_assignments'])} members.")
else:
    st.info("Buat minimal satu assembly sebelum mengalokasikan member.")

st.subheader("5 · Sub-assembly 3D preview")
if assemblies:
    preview_options = ["ALL MEMBERS", "UNASSIGNED"] + [str(row["assembly_id"]) for row in assemblies]
    selected_preview = st.selectbox("Assembly to isolate", preview_options, key="fab_preview_assembly")
    preview_ids = set(member_ids) if selected_preview == "ALL MEMBERS" else (
        {mid for mid in member_ids if mid not in st.session_state["fabrication_assignments"]}
        if selected_preview == "UNASSIGNED" else
        {mid for mid, aid in st.session_state["fabrication_assignments"].items() if aid == selected_preview}
    )
    joint_map = {str(row["joint_id"]): row for row in joints}
    profile_map = {str(row.get("profile_id")): row for row in profiles if row.get("profile_id") is not None}
    fig = go.Figure()
    shown = 0
    solid_count = 0
    for member in members:
        mid = str(member["member_id"])
        if mid not in preview_ids:
            continue
        start = joint_map.get(str(member.get("start_joint")))
        end = joint_map.get(str(member.get("end_joint")))
        if start is None or end is None:
            continue
        display_member = dict(member)
        profile = profile_map.get(str(member.get("profile_id")))
        if profile:
            for field in ("section_shape", "outer_diameter_m", "section_width_m", "section_depth_m",
                          "wall_thickness_m", "section_roll_deg", "local_y_reference"):
                if display_member.get(field) is None and profile.get(field) is not None:
                    display_member[field] = profile[field]
        start_xyz = [float(start["x_m"]), float(start["y_m"]), float(start["z_m"])]
        end_xyz = [float(end["x_m"]), float(end["y_m"]), float(end["z_m"])]
        try:
            mesh = member_section_mesh(display_member, start_xyz, end_xyz)
            fig.add_trace(go.Mesh3d(
                x=mesh["x"], y=mesh["y"], z=mesh["z"],
                i=mesh["i"], j=mesh["j"], k=mesh["k"],
                name=mid, opacity=0.82, flatshading=True,
                hovertemplate=(
                    f'{mid}<br>{display_member.get("section_shape", "SECTION")} · '
                    f'{display_member.get("profile_id", "NO PROFILE")}<br>'
                    f'{display_member.get("member_type", "MEMBER")}<extra></extra>'
                ),
            ))
            solid_count += 1
        except (KeyError, TypeError, ValueError, OverflowError):
            fig.add_trace(go.Scatter3d(
                x=[start_xyz[0], end_xyz[0]],
                y=[start_xyz[1], end_xyz[1]],
                z=[start_xyz[2], end_xyz[2]],
                mode="lines+markers", name=f"{mid} · centreline fallback",
                line={"width": 5}, marker={"size": 3},
                hovertemplate=f'{mid}<br>Section dimensions unavailable<extra></extra>',
            ))
        shown += 1
    fig.update_layout(
        height=520,
        margin={"l": 0, "r": 0, "t": 30, "b": 0},
        scene={
            "xaxis_title": "X (m)", "yaxis_title": "Y (m)", "zaxis_title": "Z (m)",
            "aspectmode": "data",
        },
        legend={"orientation": "h"},
        title=f"Assembly geometry · {selected_preview} · {shown} members",
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Section-solid preview: {solid_count}/{shown} members rendered from PIPE/BOX profile dimensions. Missing or invalid section data falls back to centreline. This is a visualization mesh, not a fabrication solid; welds, intersections, cut geometry and tolerances are not represented.")

    if selected_preview not in ("ALL MEMBERS", "UNASSIGNED"):
        d1, d2 = st.columns(2)
        with d1:
            drawing_number = st.text_input("Drawing number", value=f"FAB-{selected_preview}-001", key="fab_drawing_number")
        with d2:
            drawing_revision = st.text_input("Drawing revision", value="A", max_chars=5, key="fab_drawing_revision")
        try:
            drawing_members = []
            for source_member in members:
                drawing_member = dict(source_member)
                source_profile = profile_map.get(str(source_member.get("profile_id")))
                if source_profile:
                    for field in ("section_shape", "outer_diameter_m", "section_width_m",
                                  "section_depth_m", "wall_thickness_m", "material_grade", "material"):
                        if drawing_member.get(field) is None and source_profile.get(field) is not None:
                            drawing_member[field] = source_profile[field]
                drawing_members.append(drawing_member)
            svg_drawing = generate_subassembly_arrangement_svg(
                joints, drawing_members, selected_preview,
                st.session_state["fabrication_assignments"],
                project_name=str((st.session_state.get("main_structure_model_metadata") or {}).get("project_name", "OFFSHORE STRUCTURE")),
                drawing_number=drawing_number,
                revision=drawing_revision,
            )
            st.download_button(
                "Download 3-view sub-assembly arrangement (SVG)",
                data=svg_drawing.encode("utf-8"),
                file_name=f"{re.sub(r'[^A-Za-z0-9_.-]+', '_', drawing_number).strip('._') or 'subassembly'}.svg",
                mime="image/svg+xml",
                key="fab_download_svg_drawing",
            )
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            st.info("3-view drawing is not available yet: " + str(exc))


    st.markdown("**Member detail drawing**")
    detail_member_ids = sorted(mid for mid in preview_ids if mid in set(member_ids))
    if detail_member_ids:
        selected_detail_member = st.selectbox(
            "Select member for detail sheet", detail_member_ids, key="fab_member_detail_selection"
        )
        try:
            member_detail_svg = generate_member_detail_svg(
                joints, drawing_members, selected_detail_member, profiles,
                drawing_number=f"MEM-{selected_detail_member}-DET",
                revision=drawing_revision,
            )
            st.download_button(
                "Download member detail drawing (SVG)",
                data=member_detail_svg.encode("utf-8"),
                file_name=f"MEM-{re.sub(r'[^A-Za-z0-9_.-]+', '_', selected_detail_member)}-detail.svg",
                mime="image/svg+xml",
                key="fab_download_member_detail_svg",
            )
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            st.warning("Member detail drawing blocked: " + str(exc))
    else:
        st.caption("No source member is available in this assembly for a member detail sheet.")

    st.markdown("**Connection detail review schematic**")
    try:
        connection_readiness = build_connection_detail_readiness(joints, drawing_members, profiles)
        assembly_connection_rows = [
            row for row in connection_readiness["connections"]
            if any(entry["member_id"] in preview_ids for entry in row["incident_members"])
        ]
        if assembly_connection_rows:
            connection_options = [row["joint_id"] for row in assembly_connection_rows]
            selected_connection = st.selectbox(
                "Select shared joint for connection review",
                connection_options, key="fab_connection_review_selection",
            )
            selected_connection_row = next(
                row for row in assembly_connection_rows if row["joint_id"] == selected_connection
            )
            st.warning(
                "Fabrication-detail gate remains BLOCKED. Shared-node topology is available; "
                "use the saddle-only geometry workflow below for nominal ideal-cylinder "
                "intersection and solid-trim review. This SVG remains a topology schematic, "
                "not a fabrication detail."
            )
            with st.expander("Connection detail eligibility blockers"):
                for blocker in selected_connection_row["blockers"]:
                    st.write("- " + blocker)
            connection_svg = generate_connection_review_svg(
                joints, drawing_members, selected_connection, profiles,
                drawing_number=f"CONN-{selected_connection}-REVIEW",
                revision=drawing_revision,
            )
            st.download_button(
                "Download connection review schematic (SVG)",
                data=connection_svg.encode("utf-8"),
                file_name=f"CONN-{re.sub(r'[^A-Za-z0-9_.-]+', '_', selected_connection)}-review.svg",
                mime="image/svg+xml",
                key="fab_download_connection_review_svg",
            )
            st.markdown("**Tubular physical geometry · saddle-only validation**")
            st.caption(
                "Menghitung orientasi lokal, permukaan PIPE ID/OD, kurva intersection, dan "
                "solid trim terhadap chord. Bevel/root gap/weld/cut length tidak diterapkan."
            )
            incident_member_ids = {
                entry["member_id"] for entry in selected_connection_row["incident_members"]
            }
            leg_chord_candidates = [
                str(member.get("member_id"))
                for member in drawing_members
                if str(member.get("member_id")) in incident_member_ids
                and "LEG" in str(member.get("member_type", member.get("kind", ""))).upper()
            ]
            selected_chord_member = None
            if len(leg_chord_candidates) > 1:
                selected_chord_member = st.selectbox(
                    "Select continuous chord member",
                    leg_chord_candidates,
                    key="fab_tubular_chord_selection",
                )
            elif len(leg_chord_candidates) == 1:
                selected_chord_member = leg_chord_candidates[0]
            if st.button(
                "Build tubular physical geometry (saddle only)",
                key="fab_build_tubular_physical_geometry",
            ):
                try:
                    geometry_result = build_tubular_joint_geometry(
                        joints, drawing_members, profiles, selected_connection,
                        samples=720, build_solids=True, chord_member_id=selected_chord_member,
                        circumferential_sections=128,
                    )
                    st.session_state["tubular_joint_geometry_result"] = {
                        "source_signature": source_model_signature,
                        "joint_id": selected_connection,
                        "result": geometry_result,
                    }
                    st.session_state["tubular_joint_geometry_error"] = ""
                except (ImportError, KeyError, TypeError, ValueError, RuntimeError, OverflowError) as exc:
                    st.session_state["tubular_joint_geometry_error"] = str(exc)
                    st.session_state.pop("tubular_joint_geometry_result", None)
            if st.session_state.get("tubular_joint_geometry_error"):
                st.warning("Tubular geometry build blocked: " + st.session_state["tubular_joint_geometry_error"])
            cached_geometry = st.session_state.get("tubular_joint_geometry_result")
            if (
                cached_geometry
                and cached_geometry.get("source_signature") == source_model_signature
                and cached_geometry.get("joint_id") == selected_connection
            ):
                geo = cached_geometry["result"]
                st.metric("Outer/outer intersection point pairs", sum(
                    row["outer_outer_point_count"] for row in geo["member_pairs"]
                ))
                st.caption(
                    "Chord: " + str(geo["chord_member_id"])
                    + " · " + str(geo.get("geometry_validation_status", "ANALYTICAL CURVES ONLY"))
                )
                st.dataframe(pd.DataFrame([
                    {"Member": f["member_id"], "Length (m)": f["length_m"],
                     "Axis X": f["axis"][0], "Axis Y": f["axis"][1], "Axis Z": f["axis"][2],
                     "Local Y": str(tuple(round(v, 5) for v in f["local_y"])),
                     "Local Z": str(tuple(round(v, 5) for v in f["local_z"])),
                     "OD (m)": 2*f["outer_radius_m"], "ID (m)": 2*f["inner_radius_m"]}
                    for f in geo["frames"]
                ]), use_container_width=True, hide_index=True)
                st.dataframe(pd.DataFrame([
                    {"Member A": row["member_a"], "Member B": row["member_b"],
                     "Axis angle (deg)": row["axis_angle_deg"],
                     "Outer/outer points": row["outer_outer_point_count"],
                     "Max surface residual (m)": row["max_outer_outer_residual_m"]}
                    for row in geo["member_pairs"]
                ]), use_container_width=True, hide_index=True)
                fig = go.Figure()
                solid_result = geo.get("solid_geometry", {})
                for solid_member in solid_result.get("member_solids", []):
                    vertices = solid_member["vertices_xyz_m"]
                    faces = solid_member["faces"]
                    fig.add_trace(go.Mesh3d(
                        x=[p[0] for p in vertices], y=[p[1] for p in vertices], z=[p[2] for p in vertices],
                        i=[f[0] for f in faces], j=[f[1] for f in faces], k=[f[2] for f in faces],
                        name=solid_member["member_id"], opacity=0.55,
                    ))
                for pair in geo["member_pairs"]:
                    curve = pair["curves"]["OUTER_A__OUTER_B"]
                    if curve:
                        fig.add_trace(go.Scatter3d(
                            x=[p["xyz_m"][0] for p in curve],
                            y=[p["xyz_m"][1] for p in curve],
                            z=[p["xyz_m"][2] for p in curve],
                            mode="lines", name=f'{pair["member_a"]}/{pair["member_b"]} saddle curve',
                        ))
                fig.update_layout(
                    scene_aspectmode="data", height=620,
                    title="Tubular joint · ideal-cylinder saddle geometry",
                    margin={"l": 0, "r": 0, "t": 45, "b": 0},
                )
                st.plotly_chart(fig, use_container_width=True)
                if solid_result.get("independent_saddle_checks"):
                    st.dataframe(pd.DataFrame(solid_result["independent_saddle_checks"]),
                                 use_container_width=True, hide_index=True)
                st.warning(
                    "SADDLE-ONLY GEOMETRY REVIEW. No bevel preparation, cope allowance, "
                    "root gap, cut length, weld size or weld quantity has been generated. "
                    "OpenSCAD CSG agreement is checked separately in CI."
                )
                st.markdown("**Mesh convergence · saddle-only**")
                st.caption(
                    "Membandingkan volume dan luas permukaan solid pada resolusi keliling "
                    "48 → 72 → 96 → 128. Ini pemeriksaan sensitivitas numerik, bukan persetujuan fabrikasi."
                )
                if st.button(
                    "Run tubular saddle mesh convergence",
                    key="fab_run_tubular_mesh_convergence",
                ):
                    try:
                        convergence = build_tubular_joint_mesh_convergence(
                            joints, drawing_members, profiles, selected_connection,
                            resolutions=(48, 72, 96, 128), samples=720,
                            chord_member_id=selected_chord_member,
                            volume_tolerance=0.01, area_tolerance=0.02,
                        )
                        st.session_state["tubular_joint_convergence_result"] = {
                            "source_signature": source_model_signature,
                            "joint_id": selected_connection,
                            "result": convergence,
                        }
                        st.session_state["tubular_joint_convergence_error"] = ""
                    except (ImportError, KeyError, TypeError, ValueError, RuntimeError, OverflowError) as exc:
                        st.session_state["tubular_joint_convergence_error"] = str(exc)
                        st.session_state.pop("tubular_joint_convergence_result", None)
                if st.session_state.get("tubular_joint_convergence_error"):
                    st.warning("Mesh convergence blocked: " + st.session_state["tubular_joint_convergence_error"])
                convergence_cache = st.session_state.get("tubular_joint_convergence_result")
                if (
                    convergence_cache
                    and convergence_cache.get("source_signature") == source_model_signature
                    and convergence_cache.get("joint_id") == selected_connection
                ):
                    convergence_result = convergence_cache["result"]
                    st.metric("Mesh convergence status", convergence_result["mesh_convergence_status"])
                    st.dataframe(pd.DataFrame([
                        {
                            "Circumferential sections": run["circumferential_sections"],
                            "Member": member_id,
                            "Volume (m³)": values["volume_m3"],
                            "Surface area (m²)": values["surface_area_m2"],
                            "Topology valid": values["topology_valid"],
                            "Δ volume vs previous": run["successive_resolution_comparison"].get(member_id, {}).get("relative_volume_change"),
                            "Δ area vs previous": run["successive_resolution_comparison"].get(member_id, {}).get("relative_surface_area_change"),
                        }
                        for run in convergence_result["runs"]
                        for member_id, values in run["members"].items()
                    ]), use_container_width=True, hide_index=True)
                    st.caption(
                        "Final pair converged: "
                        + str(convergence_result["final_resolution_pair_converged"])
                        + " · Independent saddle checks: "
                        + str(convergence_result["independent_saddle_checks_pass_all_resolutions"])
                    )
                    st.warning(
                        "Numerical convergence does not establish physical accuracy, weldability, "
                        "structural capacity or fabrication readiness. Design status remains REVIEW REQUIRED."
                    )
        else:
            st.caption("No multi-member shared joint is associated with the selected assembly.")
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        st.warning("Connection review schematic blocked: " + str(exc))


st.subheader("6 · Generate preliminary BOQ")
st.caption("BOQ dibuat dari node, member, section profile, dan assignment pada canonical model aktif.")
if st.button("Generate assembly schedule & BOQ", disabled=not assemblies, key="fab_generate_boq"):
    try:
        st.session_state["fabrication_boq_result"] = generate_preliminary_boq(
            joints, members, assemblies, st.session_state["fabrication_assignments"], profiles
        )
        st.session_state["fabrication_boq_result"]["source_model_signature"] = source_model_signature
        st.session_state["fabrication_boq_source_signature"] = source_model_signature
        st.session_state["fabrication_boq_error"] = ""
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        st.session_state["fabrication_boq_error"] = str(exc)
        invalidate_fabrication_boq(st.session_state)

if st.session_state.get("fabrication_boq_error"):
    st.error(st.session_state["fabrication_boq_error"])

result = st.session_state.get("fabrication_boq_result")
if result:
    st.warning("PRELIMINARY · REVIEW REQUIRED — bukan IFC fabrication release atau procurement BOQ.")
    st.caption("Source model signature: " + str(result.get("source_model_signature", "NOT AVAILABLE")))
    totals = result["totals"]
    t1, t2, t3, t4 = st.columns(4)
    t1.metric("Member quantity", totals["member_count"])
    t2.metric("Assigned", totals["assigned_member_count"])
    t3.metric("Centreline length", f'{totals["total_centreline_length_m"]:.3f} m')
    t4.metric("Estimated mass", f'{totals["estimated_total_mass_kg"] / 1000:.3f} t')

    st.markdown("**Assembly register**")
    st.dataframe(pd.DataFrame(result["assembly_breakdown"]["assemblies"]), use_container_width=True, hide_index=True)
    interface_joints = result["assembly_breakdown"].get("interface_joints", [])
    st.markdown("**Assembly interface joints**")
    if interface_joints:
        st.dataframe(pd.DataFrame(interface_joints), use_container_width=True, hide_index=True)
        st.warning("These shared joints connect members assigned to different sub-assemblies. Their fit-up, field weld/bolting, erection sequence, and connection detailing require explicit review.")
    else:
        st.caption("No shared joint between different assigned assemblies was detected in the current assignment.")
    if result["assembly_breakdown"]["unassigned_member_ids"]:
        st.warning("Unassigned members: " + ", ".join(result["assembly_breakdown"]["unassigned_member_ids"]))

    st.markdown("**Member / preliminary cut schedule**")
    schedule = pd.DataFrame(result["member_schedule"])
    st.dataframe(schedule, use_container_width=True, hide_index=True)
    st.download_button(
        "Download member schedule CSV", schedule.to_csv(index=False).encode("utf-8"),
        file_name="member_schedule_preliminary.csv", mime="text/csv"
    )

    st.markdown("**Grouped BOQ**")
    boq = pd.DataFrame(result["boq"])
    st.dataframe(boq, use_container_width=True, hide_index=True)
    st.download_button(
        "Download BOQ CSV", boq.to_csv(index=False).encode("utf-8"),
        file_name="fabrication_boq_preliminary.csv", mime="text/csv"
    )
    metadata = st.session_state.get("main_structure_model_metadata") or {}
    xlsx_bytes = build_preliminary_boq_xlsx(
        result,
        source_model_signature=str(result.get("source_model_signature", source_model_signature)),
        project_name=str(metadata.get("project_name", "OFFSHORE STRUCTURE")),
        drawing_number=str(st.session_state.get("fab_drawing_number", "FAB-BOQ-001")),
        revision=str(st.session_state.get("fab_drawing_revision", "A")),
    )
    st.download_button(
        "Download four-sheet preliminary BOQ (Excel)",
        data=xlsx_bytes,
        file_name="fabrication_assembly_boq_preliminary.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="fab_download_xlsx",
    )
    st.caption("Workbook sheets: Assembly Register · Member Schedule · Material BOQ · Calculation Basis. Lengths are centreline-only; fabrication cut/weld quantities are excluded.")
    with st.expander("Scope limitations and calculation basis"):
        for note in result["limitations"]:
            st.write("- " + note)
        st.json({"status": result["status"], "totals": totals})
