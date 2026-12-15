"""Editable project geometry register for joints and tubular/box members."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engineering_validation.geometry.geometry_register import validate_geometry
from engineering_validation.standards_registry import METHODS, list_standards, resolve_design_basis

st.set_page_config(page_title="Geometry Builder", page_icon="📐", layout="wide")
st.title("Geometry Builder")
st.caption("JOINT & MEMBER REGISTER · CONNECTIVITY SCREENING · NO STRUCTURAL SOLVER")
st.warning("Geometry entered here is user-supplied. This page checks data integrity and basic section dimensions only. It does not verify drawings, code compliance, joint capacity, buckling, fatigue, marine growth, corrosion allowance, or design suitability.")

st.subheader("Project design basis register")
_catalog = list_standards()
basis_cols = st.columns(4)
with basis_cols[0]:
    _code = st.selectbox("Governing standard", [x["code"] for x in _catalog], key="geometry_code")
with basis_cols[1]:
    _method = st.selectbox("Design method", list(METHODS), index=list(METHODS).index("LRFD"), key="geometry_method")
with basis_cols[2]:
    _edition = st.text_input("Adopted edition / year", key="geometry_edition")
with basis_cols[3]:
    _jurisdiction = st.text_input("Jurisdiction / authority", key="geometry_jurisdiction")
_project_basis = resolve_design_basis(_code, _method, _edition, _jurisdiction)
st.info("Design basis is attached to the geometry register for downstream structural and joint checks. This page does not calculate code resistance.")

if "geometry_joints" not in st.session_state:
    st.session_state["geometry_joints"] = pd.DataFrame(columns=["joint_id", "x_m", "y_m", "z_m"])
if "geometry_members" not in st.session_state:
    st.session_state["geometry_members"] = pd.DataFrame(columns=[
        "member_id", "member_type", "start_joint", "end_joint", "section_shape",
        "outer_diameter_m", "section_width_m", "section_depth_m", "wall_thickness_m", "material"])

st.subheader("1. Joint coordinates")
st.caption("Global Cartesian coordinates in metres. Use a consistent project coordinate system.")
joints_df = st.data_editor(st.session_state["geometry_joints"], num_rows="dynamic",
    use_container_width=True, key="geometry_joints_editor",
    column_config={"joint_id": st.column_config.TextColumn("Joint ID", required=True),
                   "x_m": st.column_config.NumberColumn("X (m)", required=True, format="%.4f"),
                   "y_m": st.column_config.NumberColumn("Y (m)", required=True, format="%.4f"),
                   "z_m": st.column_config.NumberColumn("Z (m)", required=True, format="%.4f")})
st.session_state["geometry_joints"] = joints_df

st.subheader("2. Member connectivity and section")
st.caption("Each member connects two existing joint IDs. PIPE uses outside diameter; BOX/RHS/SHS uses outer width and depth. Wall thickness is geometric input, not certified section properties.")
members_df = st.data_editor(st.session_state["geometry_members"], num_rows="dynamic",
    use_container_width=True, key="geometry_members_editor",
    column_config={
        "member_id": st.column_config.TextColumn("Member ID", required=True),
        "member_type": st.column_config.SelectboxColumn("Member type", options=["LEG", "BRACE", "CHORD", "PILE", "COLUMN", "BEAM", "HORIZONTAL", "OTHER"]),
        "start_joint": st.column_config.TextColumn("Start joint ID", required=True),
        "end_joint": st.column_config.TextColumn("End joint ID", required=True),
        "section_shape": st.column_config.SelectboxColumn("Section shape", options=["PIPE", "BOX", "RHS", "SHS"]),
        "outer_diameter_m": st.column_config.NumberColumn("Pipe OD (m)", format="%.4f"),
        "section_width_m": st.column_config.NumberColumn("Box width B (m)", format="%.4f"),
        "section_depth_m": st.column_config.NumberColumn("Box depth H (m)", format="%.4f"),
        "wall_thickness_m": st.column_config.NumberColumn("Wall (m)", format="%.4f"),
        "material": st.column_config.TextColumn("Material / grade")})
st.session_state["geometry_members"] = members_df

left, right = st.columns(2)
with left:
    if st.button("Validate geometry register", type="primary", use_container_width=True):
        try:
            st.session_state["geometry_validation_report"] = validate_geometry(joints_df.to_dict("records"), members_df.to_dict("records"))
        except Exception as exc:
            st.error(f"Validation could not be completed: {exc}")
with right:
    if st.button("Clear geometry register", use_container_width=True):
        st.session_state["geometry_joints"] = pd.DataFrame(columns=["joint_id", "x_m", "y_m", "z_m"])
        st.session_state["geometry_members"] = pd.DataFrame(columns=["member_id", "member_type", "start_joint", "end_joint", "section_shape", "outer_diameter_m", "section_width_m", "section_depth_m", "wall_thickness_m", "material"])
        st.session_state.pop("geometry_validation_report", None)
        st.rerun()

report = st.session_state.get("geometry_validation_report")
if report:
    st.divider()
    st.subheader("3. Geometry integrity report")
    metrics = st.columns(3)
    metrics[0].metric("Joints", report["joint_count"])
    metrics[1].metric("Members", report["member_count"])
    metrics[2].metric("Valid register", "YES" if report["valid"] else "NO")
    if report["valid"]:
        st.success("Basic geometry and connectivity checks passed. This is not engineering design acceptance.")
    else:
        st.error("Geometry register requires correction before downstream use.")
        for issue in report["issues"]: st.write(f"- {issue}")
    if report["derived_members"]:
        st.markdown("#### Derived geometric quantities")
        st.dataframe(pd.DataFrame(report["derived_members"]), use_container_width=True, hide_index=True)
        st.caption("Section area and geometric volume use the entered hollow pipe or rectangular section. Excludes welds, corrosion allowance, coatings, marine growth, fittings and material density; not mass or capacity.")
    export = {"schema_version": "2.0", "record_type": "offshore_geometry_register",
              "joints": joints_df.to_dict(orient="records"), "members": members_df.to_dict(orient="records"),
              "validation": report, "design_basis_register": _project_basis,
              "design_basis_implementation": "CATALOG_ONLY — no code-specific structural checks active",
              "engineering_status": "INPUT SCREENING ONLY — NOT DESIGN APPROVAL"}
    st.download_button("Download geometry register (JSON)",
        data=json.dumps(export, indent=2, default=str, ensure_ascii=False).encode("utf-8"),
        file_name="offshore_geometry_register.json", mime="application/json")
else:
    st.info("Add joints and members, or publish a model from Main Structure Model Builder, then run validation. No example project geometry is preloaded.")

st.subheader("Downstream workflow boundary")
st.markdown("- Geometry must be reconciled against controlled drawings and coordinate references.\n- Section schedules, material grades, tolerances, corrosion allowances, and connection details require separate controlled inputs.\n- Only validated and independently reviewed geometry should be considered for later FEM or hydrodynamic solver integration.")
