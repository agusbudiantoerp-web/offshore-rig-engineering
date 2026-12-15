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
from engineering_validation.benchmarks.jackup_independent_spectral_benchmark import (
    independent_jackup_finite_depth_benchmark,
)

st.set_page_config(page_title="Offshore Structural Benchmarks", page_icon="🌊", layout="wide")
st.title("Offshore Structural Reference Benchmarks")
st.caption("ILLUSTRATIVE ONLY · Independent Morison and spectral benchmarks · Not project design or approval")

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
            st.session_state["fixed_leg_reference_result"] = result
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
        member_colors = {"LEG": "#2563eb", "HORIZONTAL": "#16a34a", "DIAGONAL": "#d97706"}
        for member in model.members:
            a, b = node_map[member.start], node_map[member.end]
            fig.add_trace(go.Scatter3d(
                x=[a.x, b.x], y=[a.y, b.y], z=[a.z, b.z],
                mode="lines", name=member.kind,
                legendgroup=member.kind,
                showlegend=member.id == next(m.id for m in model.members if m.kind == member.kind),
                line={"width": 5 if member.kind == "LEG" else 3, "color": member_colors[member.kind]},
                hovertext=f"{member.id} · Ø{member.diameter_m:.2f} m",
                hoverinfo="text",
            ))
        fig.update_layout(
            height=620,
            scene={"xaxis_title": "X (m)", "yaxis_title": "Y (m)",
                   "zaxis_title": "Z (m)", "aspectmode": "data"},
            margin={"l": 0, "r": 0, "t": 10, "b": 0},
            legend_title="Member type",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("#### Member-by-member load table")
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download member load CSV", df.to_csv(index=False).encode("utf-8"), "fixed_leg_member_loads_illustrative.csv", "text/csv")
        st.bar_chart(df.set_index("member_id")["force_magnitude_N"])
        st.caption("The force/moment columns are hydrodynamic resultants about the stated origin. No structural reactions or beam-end moments are inferred.")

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
