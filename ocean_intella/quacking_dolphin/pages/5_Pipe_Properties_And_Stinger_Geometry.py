"""Pipe section, coating and stinger geometry workbench."""
import json

import streamlit as st

from engineering_validation.pipe_section import PipeSectionInputs, calculate_pipe_section
from engineering_validation.stinger_geometry import calculate_stinger_geometry

st.set_page_config(page_title="Pipe Properties & Stinger Geometry", page_icon="🧮", layout="wide")
st.title("🧮 Pipe Properties & Stinger Geometry")
st.caption("Deterministic preliminary calculations · SI outputs · Human engineering review required")
st.warning(
    "This utility calculates concentric pipe/coating geometry, mass per unit length, "
    "buoyancy and ideal circular stinger geometry. It does not replace the inherited "
    "static pipelay solver or establish structural/code acceptance."
)

st.subheader("1 · Pipe section and material properties")
a, b, c = st.columns(3)
with a:
    od = st.number_input("Steel outside diameter (mm)", min_value=1.0, value=323.9, step=1.0)
    wall = st.number_input("Steel wall thickness (mm)", min_value=0.1, value=14.2, step=0.1)
    rho_steel = st.number_input("Steel density (kg/m³)", min_value=1.0, value=7850.0, step=10.0)
with b:
    fbe = st.number_input("FBE thickness (mm)", min_value=0.0, value=0.5, step=0.1)
    rho_fbe = st.number_input("FBE density (kg/m³)", min_value=0.0, value=1300.0, step=10.0)
    concrete = st.number_input("Concrete coating thickness (mm)", min_value=0.0, value=50.0, step=1.0)
with c:
    rho_concrete = st.number_input("Concrete density (kg/m³)", min_value=0.0, value=2250.0, step=10.0)
    rho_water = st.number_input("Seawater density (kg/m³)", min_value=1.0, value=1025.0, step=1.0)

if st.button("Calculate pipe properties", type="primary"):
    try:
        result = calculate_pipe_section(PipeSectionInputs(
            steel_od_mm=od, steel_wall_thickness_mm=wall, steel_density_kg_m3=rho_steel,
            fbe_thickness_mm=fbe, fbe_density_kg_m3=rho_fbe,
            concrete_thickness_mm=concrete, concrete_density_kg_m3=rho_concrete,
            seawater_density_kg_m3=rho_water,
        ))
        st.session_state["qd_pipe_result"] = result
    except ValueError as exc:
        st.error(str(exc))

result = st.session_state.get("qd_pipe_result")
if result:
    st.markdown("#### Pipe weight and buoyancy results")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Dry mass", f'{result["dry_mass_kg_per_m"]:.2f} kg/m')
    m2.metric("Displaced water", f'{result["displaced_water_mass_kg_per_m"]:.2f} kg/m')
    m3.metric("Submerged mass", f'{result["submerged_mass_kg_per_m"]:.2f} kg/m')
    m4.metric("Submerged weight", f'{result["submerged_weight_N_per_m"]:.2f} N/m')
    st.info(f'Buoyancy state: {result["buoyancy_state"]}')
    st.json({k: v for k, v in result.items() if k not in ("notices",)})
    for notice in result["notices"]:
        st.caption(f"• {notice}")
    st.download_button(
        "Download pipe calculation JSON",
        data=json.dumps(result, indent=2),
        file_name="pipe_section_calculation.json",
        mime="application/json",
    )

st.divider()
st.subheader("2 · Ideal circular stinger geometry")
x, y = st.columns(2)
with x:
    radius = st.number_input("Stinger radius R (m)", min_value=0.1, value=135.0, step=1.0)
with y:
    chord = st.number_input("Stinger chord CL (m)", min_value=0.1, value=60.0, step=1.0)
if st.button("Calculate stinger geometry"):
    try:
        st.session_state["qd_stinger_result"] = calculate_stinger_geometry(radius, chord)
    except ValueError as exc:
        st.error(str(exc))

stinger = st.session_state.get("qd_stinger_result")
if stinger:
    s1, s2, s3 = st.columns(3)
    s1.metric("Central angle", f'{stinger["central_angle_deg"]:.3f}°')
    s2.metric("Arc length", f'{stinger["arc_length_m"]:.3f} m')
    s3.metric("Sagitta", f'{stinger["sagitta_m"]:.3f} m')
    st.json(stinger)

st.caption("All default values are illustrative. Confirm project specifications, coating build-up, contents and environmental data before engineering use.")
