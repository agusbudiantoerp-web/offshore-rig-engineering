"""Customizable pipe-rack project entry point using the shared canonical model."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engineering_validation.geometry.main_structure_model import (
    build_custom_pipe_rack,
    invalidate_stale_fem_results,
)
from engineering_validation.geometry.member_assignment import (
    MATERIALS,
    default_profile_catalog,
)

st.title("🏭 Onshore Structural Engineering · Pipe Rack")
st.caption("CUSTOMIZABLE TEMPLATE · ONE CANONICAL MODEL · SHARED FEM / CONNECTION / FABRICATION")

st.info(
    "Pipe Rack dibuat di sini sebagai model awal, lalu diteruskan ke Main Structure Model Builder. "
    "Model yang sama digunakan oleh Geometry Register, FEM, connection review, fabrication assembly, BOQ dan report."
)

st.subheader("1 · Define rack geometry")
st.caption(
    "X = arah memanjang rack, Y = lebar rack, Z = elevasi. "
    "Masukkan jarak tiap bay dan elevasi tier secara terpisah; semua nilai dalam meter."
)

with st.form("custom_pipe_rack_generator", clear_on_submit=False):
    c1, c2 = st.columns(2)
    with c1:
        x_spacing_text = st.text_input(
            "Longitudinal X bay spacings (m)",
            value="6, 6, 6",
            help="Contoh 6, 6, 7.5 menghasilkan tiga bay dengan panjang berbeda.",
        )
        y_spacing_text = st.text_input(
            "Transverse Y bay spacings (m)",
            value="3, 3",
            help="Contoh 3, 3 menghasilkan rack dengan dua bay melintang.",
        )
        tier_text = st.text_input(
            "Tier elevations Z (m)",
            value="0, 4.5, 8.0",
            help="Harus dimulai dari elevasi dasar 0 m dan meningkat secara berurutan.",
        )
    with c2:
        arrangement = st.selectbox(
            "Rack arrangement",
            ["Multi-tier", "Single-tier", "Modular / multi-bay"],
            index=0,
        )
        longitudinal_bracing = st.checkbox("Longitudinal side-frame bracing", value=True)
        transverse_bracing = st.checkbox("Transverse end-frame bracing", value=True)
        st.caption("Bracing dibuat sebagai diagonal centreline member. Perlu review konfigurasi, clearance pipa, akses dan kebutuhan expansion bay.")

    st.markdown("#### Primary member profile")
    s1, s2, s3 = st.columns(3)
    with s1:
        section_shape = st.selectbox("Section", ["PIPE", "BOX / RHS / SHS"])
        material = st.selectbox("Material grade", list(MATERIALS), index=0)
    with s2:
        if section_shape == "PIPE":
            outer_diameter = st.number_input("Pipe OD (m)", min_value=0.02, max_value=3.0, value=0.4064, step=0.0254)
        else:
            section_width = st.number_input("Box width B (m)", min_value=0.02, max_value=3.0, value=0.40, step=0.025)
    with s3:
        if section_shape == "PIPE":
            wall_thickness = st.number_input("Wall thickness (m)", min_value=0.001, max_value=0.5, value=0.0127, step=0.001)
        else:
            section_depth = st.number_input("Box depth H (m)", min_value=0.02, max_value=3.0, value=0.30, step=0.025)
            wall_thickness = st.number_input("Wall thickness (m)", min_value=0.001, max_value=0.5, value=0.012, step=0.001)

    generate = st.form_submit_button("Generate customizable Pipe Rack model", type="primary", use_container_width=True)

if generate:
    try:
        parse_values = lambda raw: [float(item.strip()) for item in raw.split(",") if item.strip()]
        x_spacings = parse_values(x_spacing_text)
        y_spacings = parse_values(y_spacing_text)
        elevations = parse_values(tier_text)
        profile = {
            "section_shape": "PIPE" if section_shape == "PIPE" else "BOX",
            "material": material,
            "wall_thickness_m": float(wall_thickness),
        }
        if section_shape == "PIPE":
            profile["outer_diameter_m"] = float(outer_diameter)
        else:
            profile.update({
                "section_width_m": float(section_width),
                "section_depth_m": float(section_depth),
            })

        joints, members = build_custom_pipe_rack(
            x_spacings, y_spacings, elevations, profile,
            add_longitudinal_bracing=longitudinal_bracing,
            add_transverse_bracing=transverse_bracing,
        )
        # Give columns, beams and braces distinct editable profile identities.
        # They start from the selected nominal section, but users can change
        # dimensions/materials independently in the shared Structure Builder.
        profile_ids = {
            "COLUMN": "PIPE_RACK_COLUMN",
            "BEAM": "PIPE_RACK_BEAM",
            "BRACE": "PIPE_RACK_BRACE",
        }
        for member in members:
            role = str(member.get("member_type", "")).upper()
            member["profile_id"] = profile_ids.get(role, "PIPE_RACK_BEAM")
            member["material_grade"] = material

        profile_rows = []
        for role, profile_id in profile_ids.items():
            profile_rows.append({
                "profile_id": profile_id,
                "section_shape": profile["section_shape"],
                "outer_diameter_m": profile.get("outer_diameter_m"),
                "section_width_m": profile.get("section_width_m"),
                "section_depth_m": profile.get("section_depth_m"),
                "wall_thickness_m": profile["wall_thickness_m"],
                "material_grade": material,
                **MATERIALS[material],
            })
        replaced_ids = set(profile_ids.values())
        catalog = [
            row for row in default_profile_catalog()
            if str(row.get("profile_id")) not in replaced_ids
        ]
        catalog.extend(profile_rows)

        st.session_state["main_structure_joints"] = pd.DataFrame(joints)
        # A regenerated rack is a new engineering model: never silently reuse
        # foundation restraints from the previous geometry.
        st.session_state["main_structure_support_types"] = {}
        for joint in joints:
            if abs(float(joint.get("z_m", 0.0))) <= 1e-9:
                support_widget_key = f"pipe_rack_support_{joint['joint_id']}"
                if support_widget_key in st.session_state:
                    del st.session_state[support_widget_key]
        st.session_state["main_structure_members"] = pd.DataFrame(members)
        st.session_state["main_structure_profiles"] = pd.DataFrame(catalog)
        st.session_state["main_structure_model_source"] = "CUSTOM PIPE RACK"
        st.session_state["main_structure_model_metadata"] = {
            "structure_type": "PIPE RACK",
            "rack_arrangement": arrangement,
            "x_bay_spacings_m": x_spacings,
            "y_bay_spacings_m": y_spacings,
            "tier_elevations_m": elevations,
            "longitudinal_bracing": bool(longitudinal_bracing),
            "transverse_bracing": bool(transverse_bracing),
        }
        st.session_state["main_model_mode"] = "3D CAD manual drawing"
        st.session_state["main_model_shape"] = "PIPE" if section_shape == "PIPE" else "BOX / RHS / SHS"
        st.session_state["main_model_material"] = material
        st.session_state.pop("main_structure_model", None)
        invalidate_stale_fem_results(st.session_state, "__CUSTOM_PIPE_RACK_DRAFT__")
        st.session_state["pipe_rack_generation_summary"] = {
            "joint_count": len(joints),
            "member_count": len(members),
            "tier_count": len(elevations) - 1,
            "bay_count_x": len(x_spacings),
            "bay_count_y": len(y_spacings),
        }
        st.success("Pipe Rack generated in the shared canonical model session. Columns, beams and braces have separate editable profile IDs; inspect and edit their dimensions and materials in the 3D builder.")
    except (TypeError, ValueError, OverflowError) as exc:
        st.error("Pipe Rack generation blocked: " + str(exc))

summary = st.session_state.get("pipe_rack_generation_summary")
if summary:
    st.subheader("2 · Generated model summary")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Nodes", summary["joint_count"])
    m2.metric("Members", summary["member_count"])
    m3.metric("Upper tiers", summary["tier_count"])
    m4.metric("X bays", summary["bay_count_x"])
    st.caption(f'Transverse Y bays: {summary["bay_count_y"]}. Column, beam and brace profiles are separately assigned and editable in the shared model builder.')
    st.page_link(
        "pages/0_Main_Structure_Model_Builder.py",
        label="Open shared 3D Structure Model Builder",
        icon="🏗️",
        use_container_width=True,
    )

st.subheader("3 · Explicit column-base support register")
if (
    st.session_state.get("main_structure_model_source") == "CUSTOM PIPE RACK"
    and isinstance(st.session_state.get("main_structure_joints"), pd.DataFrame)
):
    rack_joints = st.session_state["main_structure_joints"]
    base_rows = rack_joints[
        pd.to_numeric(rack_joints["z_m"], errors="coerce").abs() <= 1e-9
    ].sort_values(["y_m", "x_m"])
    prior_supports = st.session_state.get("main_structure_support_types", {})
    support_options = ["FREE", "PINNED", "FIXED", "ROLLER_Z"]
    st.caption(
        "Assign each column-base joint explicitly. FREE is retained until you choose a restraint; "
        "the assignment is passed to the shared FEM page using the same canonical joint IDs."
    )
    support_cols = st.columns(2)
    assigned_supports = {}
    for index, joint in enumerate(base_rows.to_dict("records")):
        jid = str(joint["joint_id"])
        default = prior_supports.get(jid, "FREE")
        if default not in support_options:
            default = "FREE"
        with support_cols[index % 2]:
            selected_support = st.selectbox(
                f"{jid} · base support",
                support_options,
                index=support_options.index(default),
                key=f"pipe_rack_support_{jid}",
            )
        if selected_support != "FREE":
            assigned_supports[jid] = selected_support
    st.session_state["main_structure_support_types"] = assigned_supports
    st.caption(
        f"{len(assigned_supports)} of {len(base_rows)} base joints have explicit support assignments. "
        "Verify the physical foundation / anchor model before analysis."
    )

st.subheader("4 · Integrated engineering workflow")
st.page_link("pages/3_Project_Setup.py", label="Project Setup & Design Basis", icon="📁", use_container_width=True)
st.page_link("pages/0_Main_Structure_Model_Builder.py", label="3D Geometry, node/member editing and section assignment", icon="📐", use_container_width=True)
st.page_link("pages/8_FEM_Load_Cases_And_Structural_Response.py", label="Load Cases & Structural Response", icon="🧮", use_container_width=True)
st.page_link("pages/6_Connection_Detail_And_Joint_Design.py", label="Connection Detail & Joint Review", icon="🔩", use_container_width=True)
st.page_link("pages/9_FEM_Validation_And_Design_Checks.py", label="FEM Validation & Design Checks", icon="🧪", use_container_width=True)
st.page_link("pages/9_Fabrication_Assembly_BOQ.py", label="Sub-Assembly Drawing & Fabrication BOQ", icon="🧩", use_container_width=True)

st.subheader("5 · Load register to be completed")
st.markdown(
    "- Structural self-weight and permanent attachments.\n"
    "- Pipe operating, empty, hydrotest and maintenance loads.\n"
    "- Thermal anchor, guide, friction and occasional piping reactions from piping stress analysis.\n"
    "- Wind, seismic, rain/ponding where relevant, and project-defined accidental loads.\n"
    "- Cable trays, equipment, platforms, ladders and access loads."
)
st.warning(
    "This generator creates structural centreline geometry only. It does not implement piping flexibility/stress analysis, "
    "thermal expansion, pipe support reactions, pipe clearance, fire/blast, or jurisdiction-specific load combinations. "
    "Import and reconcile verified piping reactions before design use."
)
st.error(
    "STATUS: REVIEW REQUIRED. Template dimensions, member assignments, support conditions, loads, "
    "connections and design checks require project-specific engineering verification and independent review."
)
