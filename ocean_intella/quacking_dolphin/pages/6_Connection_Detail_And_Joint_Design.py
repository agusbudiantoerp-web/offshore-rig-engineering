"""Connection detail and preliminary bolted/welded joint screening workbench."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from io import BytesIO

import plotly.graph_objects as go
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from engineering_validation.connection_design import (
    BoltedConnection, ConnectionLoads, WeldedConnection,
    calculate_bolted_connection, calculate_welded_connection,
)
from engineering_validation.standards_registry import METHODS, list_standards, resolve_design_basis

st.set_page_config(page_title="Connection Detail & Joint Design", page_icon="🔩", layout="wide")
st.title("🔩 Connection Detail & Joint Design")
st.caption("Bolted connection · Fixed welded connection · Preliminary screening · SI units")
st.warning(
    "All results are preliminary screening only. This page does not establish code compliance, "
    "structural adequacy, fabrication acceptance or offshore fitness for purpose. Every result "
    "remains REVIEW REQUIRED pending independent qualified engineering verification."
)

kind = st.radio("Connection method", ["Bolted connection", "Welded connection — fixed"], horizontal=True)
st.subheader("0 · Project and joint traceability")
meta1, meta2, meta3 = st.columns(3)
with meta1:
    project_ref = st.text_input("Project / package reference", value="DEMO-PROJECT")
with meta2:
    joint_ref = st.text_input("Joint / connection ID", value="JNT-001")
with meta3:
    member_ref = st.text_input("Connected member IDs", value="MEMBER-A / MEMBER-B")
standards = list_standards()
standard_options = [item["code"] for item in standards]
basis_col1, basis_col2, basis_col3 = st.columns(3)
with basis_col1:
    design_basis = st.selectbox("Governing design / reference standard", standard_options, index=standard_options.index("API RP 2A-LRFD"))
with basis_col2:
    _method_options = ["LRFD"] if design_basis == "API RP 2A-LRFD" else (["WSD"] if design_basis == "API RP 2A-WSD" else list(METHODS))
    design_method = st.selectbox("Design method", _method_options, index=0)
with basis_col3:
    standard_edition = st.text_input("Contractually adopted edition / year", placeholder="Enter edition required by project")
jurisdiction = st.text_input("Jurisdiction / project authority", placeholder="e.g. Indonesia / project-specific authority")
basis = resolve_design_basis(design_basis, design_method, standard_edition, jurisdiction)
selected_standard = basis["standard"]
st.caption(f"{selected_standard['title']} · {selected_standard['discipline']} · {selected_standard['role']} · {selected_standard['scope']}")
st.info("Default fixed-offshore basis is API RP 2A-LRFD. Select API RP 2A-WSD to use the WSD method. The selected basis is enforced as a paired standard/method and saved in the PDF/JSON calculation record.")
st.warning(
    "STANDARD CATALOGUE / IMPLEMENTATION GATE: this selection is captured in the calculation record "
    "and classifies the required discipline, but the current connection equations are not yet "
    "clause-verified against this standard. No LRFD/ASD/WSD factors or code load combinations are "
    "applied. Do not interpret the result as compliance with the selected code."
)
with st.expander("Browse available standards and implementation status"):
    for item in standards:
        st.write(f"**{item['code']}** — {item['title']} · {item['role']} · {item['implementation']}")

st.subheader("1 · Connection loads")
l1, l2, l3, l4 = st.columns(4)
with l1:
    axial = st.number_input("Axial tension N (kN)", min_value=0.0, value=100.0, step=10.0)
with l2:
    shear = st.number_input("Shear V (kN)", min_value=0.0, value=80.0, step=10.0)
with l3:
    moment = st.number_input("Moment M (kN·m)", min_value=0.0, value=25.0, step=5.0)
with l4:
    lever = st.number_input("Moment lever arm (mm)", min_value=1.0, value=300.0, step=10.0)

st.subheader("2 · Material and connection geometry")
if kind == "Bolted connection":
    c1, c2, c3 = st.columns(3)
    with c1:
        bolt_count = st.number_input("Number of bolts", min_value=1, value=8, step=1)
        bolt_d = st.number_input("Bolt diameter (mm)", min_value=1.0, value=20.0, step=1.0)
        bolt_fu = st.number_input("Bolt ultimate strength Fu (MPa)", min_value=1.0, value=800.0, step=10.0)
    with c2:
        shear_planes = st.number_input("Shear planes per bolt", min_value=1, value=1, step=1)
        plate_t = st.number_input("Connected plate thickness (mm)", min_value=1.0, value=16.0, step=1.0)
        plate_fu = st.number_input("Plate ultimate strength Fu (MPa)", min_value=1.0, value=450.0, step=10.0)
    with c3:
        edge = st.number_input("Bolt centre to edge distance (mm)", min_value=1.0, value=45.0, step=1.0)
        pitch = st.number_input("Bolt pitch (mm)", min_value=1.0, value=70.0, step=1.0)
        bolt_columns = st.number_input("Bolt columns in schematic", min_value=1, max_value=12, value=2, step=1)
        bolt_rows = (int(bolt_count) + int(bolt_columns) - 1) // int(bolt_columns)
        st.caption(f"Displayed layout: {bolt_rows} row(s) × {int(bolt_columns)} column(s), with {int(bolt_count)} bolts. Layout is visual only; current capacity calculation still assumes equal load sharing.")
else:
    c1, c2, c3 = st.columns(3)
    with c1:
        weld_leg = st.number_input("Fillet weld leg size (mm)", min_value=1.0, value=8.0, step=1.0)
        weld_length = st.number_input("Effective total weld length (mm)", min_value=1.0, value=600.0, step=10.0)
    with c2:
        electrode_fu = st.number_input("Electrode strength FEXX (MPa)", min_value=1.0, value=490.0, step=10.0)
        plate_t = st.number_input("Connected plate thickness (mm)", min_value=1.0, value=16.0, step=1.0)
    with c3:
        plate_fu = st.number_input("Plate ultimate strength Fu (MPa)", min_value=1.0, value=450.0, step=10.0)
        st.caption("Schematic: continuous fillet weld, uniform throat stress idealisation.")

st.subheader("3 · Dimensioned connection schematic")
fig = go.Figure()
fig.add_shape(type="rect", x0=0, y0=0, x1=10, y1=4, line=dict(width=2), fillcolor="rgba(80,130,180,0.15)")
fig.add_shape(type="rect", x0=4.2, y0=0.5, x1=5.8, y1=3.5, line=dict(width=2), fillcolor="rgba(150,150,150,0.35)")
if kind == "Bolted connection":
    cols = int(bolt_columns)
    rows = (int(bolt_count) + cols - 1) // cols
    x_positions = [4.35 + (i * 1.3 / max(cols - 1, 1)) for i in range(cols)]
    y_positions = [3.1 - (j * 2.2 / max(rows - 1, 1)) for j in range(rows)]
    placed = 0
    for yy in y_positions:
        for xx in x_positions:
            if placed >= int(bolt_count):
                break
            fig.add_shape(type="circle", x0=xx-0.13, y0=yy-0.13, x1=xx+0.13, y1=yy+0.13, line=dict(width=2), fillcolor="white")
            placed += 1
    fig.add_annotation(x=5, y=3.8, text=f"{int(bolt_count)} bolts · Ø{bolt_d:.0f} mm · layout {rows} × {cols}", showarrow=False)
    fig.add_annotation(x=7.5, y=2.0, text=f"Plate t = {plate_t:.1f} mm<br>Nominal pitch = {pitch:.1f} mm<br>Edge = {edge:.1f} mm", showarrow=False)
else:
    fig.add_shape(type="rect", x0=4.0, y0=0.35, x1=4.2, y1=3.65, line=dict(width=1), fillcolor="rgba(220,120,50,0.8)")
    fig.add_shape(type="rect", x0=5.8, y0=0.35, x1=6.0, y1=3.65, line=dict(width=1), fillcolor="rgba(220,120,50,0.8)")
    fig.add_annotation(x=5, y=3.8, text=f"Fillet weld · leg {weld_leg:.1f} mm", showarrow=False)
    fig.add_annotation(x=7.5, y=2.0, text=f"Effective length = {weld_length:.1f} mm<br>Plate t = {plate_t:.1f} mm", showarrow=False)
fig.add_annotation(x=1.0, y=3.5, text="Connected member", showarrow=False)
fig.add_annotation(x=9.0, y=0.5, text="Support / gusset", showarrow=False)
fig.update_layout(height=330, margin=dict(l=10, r=10, t=30, b=10), xaxis=dict(visible=False, range=[0, 10]), yaxis=dict(visible=False, range=[0, 4]), showlegend=False)
st.plotly_chart(fig, use_container_width=True)
st.caption("Schematic is conceptual and not a fabrication drawing. Bolt layout and weld path must be defined from the actual joint geometry.")

if st.button("Run connection screening calculation", type="primary"):
    try:
        loads = ConnectionLoads(
            axial_tension_N=axial * 1000.0,
            shear_N=shear * 1000.0,
            moment_Nm=moment * 1000.0,
            lever_arm_m=lever / 1000.0,
        )
        if kind == "Bolted connection":
            result = calculate_bolted_connection(loads, BoltedConnection(
                bolt_count=int(bolt_count), bolt_diameter_mm=bolt_d, bolt_fu_mpa=bolt_fu,
                shear_planes=int(shear_planes), plate_thickness_mm=plate_t,
                plate_fu_mpa=plate_fu, edge_distance_mm=edge, pitch_mm=pitch,
                bolt_rows=bolt_rows, bolt_columns=int(bolt_columns),
            ))
        else:
            result = calculate_welded_connection(loads, WeldedConnection(
                weld_leg_mm=weld_leg, effective_length_mm=weld_length,
                electrode_fu_mpa=electrode_fu, plate_thickness_mm=plate_t,
                plate_fu_mpa=plate_fu,
            ))
        result["generated_utc"] = datetime.now(timezone.utc).isoformat()
        result["traceability"] = {
            "project_reference": project_ref,
            "joint_reference": joint_ref,
            "connected_member_ids": member_ref,
            "design_basis": basis,
            "design_standard": design_basis,
            "design_method": design_method,
            "standard_edition": standard_edition,
            "jurisdiction": jurisdiction,
            "design_standard_implementation": basis["implementation_status"],
            "numerical_code_checks_enabled": basis["numerical_code_checks_enabled"],
            "calculation_effect": basis["calculation_effect"],
            "calculation_module": "engineering_validation.connection_design",
            "calculation_revision": "preliminary-screening-v1",
        }
        result["governance"] = "REVIEW REQUIRED — independent engineering verification required."
        st.session_state["connection_design_result"] = result
    except ValueError as exc:
        st.error(f"Input validation failed: {exc}")

result = st.session_state.get("connection_design_result")
if result:
    st.divider()
    st.subheader("4 · Calculation results")
    st.error(f"STATUS: {result['status']} · Screening: {result['screening_result']}")
    st.markdown("**Project / joint traceability**")
    st.json(result["traceability"])
    st.error("DESIGN CODE STATUS: CATALOG_ONLY — numerical code provisions and factors are not enabled for this calculation.")
    st.json(result["demands"])
    st.markdown("**Nominal screening resistances**")
    st.json(result["nominal_screening_resistances"])
    st.markdown("**Utilization ratios**")
    st.json(result["utilization_ratios"])
    st.markdown("**Calculation basis**")
    st.write(result["calculation_basis"])
    st.markdown("**Limitations / excluded checks**")
    for item in result["limitations"]:
        st.write(f"• {item}")

    def make_pdf(payload: dict) -> bytes:
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        story = [
            Paragraph("OFFSHORE RIG — CONNECTION CALCULATION REPORT", styles["Title"]),
            Spacer(1, 10),
            Paragraph("PRELIMINARY SCREENING ONLY · REVIEW REQUIRED", styles["Heading2"]),
            Paragraph(f"Generated (UTC): {payload['generated_utc']}", styles["BodyText"]),
            Paragraph(f"Connection type: {payload['connection_type']}", styles["BodyText"]),
            Spacer(1, 10),
        ]
        story.append(Paragraph("Traceability", styles["Heading2"]))
        trace_rows = [["Field", "Recorded value"]] + [[str(k), str(v)] for k, v in payload["traceability"].items()]
        trace_table = Table(trace_rows, colWidths=[180, 320], repeatRows=1)
        trace_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24364b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
        ]))
        story.extend([trace_table, Spacer(1, 8)])
        for section in ("inputs", "demands", "nominal_screening_resistances", "utilization_ratios"):
            story.append(Paragraph(section.replace("_", " ").title(), styles["Heading2"]))
            rows = [["Parameter", "Value"]]
            source = payload.get(section, {})
            if section == "inputs":
                for group, vals in source.items():
                    for key, value in vals.items():
                        rows.append([f"{group}.{key}", str(value)])
            else:
                rows.extend([[str(k), str(v)] for k, v in source.items()])
            table = Table(rows, colWidths=[250, 250], repeatRows=1)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24364b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            story.extend([table, Spacer(1, 8)])
        story.append(Paragraph("Calculation basis", styles["Heading2"]))
        story.append(Paragraph(payload["calculation_basis"], styles["BodyText"]))
        story.append(Paragraph("Limitations", styles["Heading2"]))
        for item in payload["limitations"]:
            story.append(Paragraph("• " + item, styles["BodyText"]))
        story.append(Spacer(1, 10))
        story.append(Paragraph("This report is not a fabrication drawing, code compliance certificate, design approval or authorization for offshore operations. Independent qualified engineering review is mandatory.", styles["Italic"]))
        doc.build(story)
        return buffer.getvalue()

    st.download_button("Download calculation report PDF", data=make_pdf(result),
                       file_name="offshore_connection_calculation_report.pdf", mime="application/pdf")
    st.download_button("Download full calculation record JSON", data=json.dumps(result, indent=2),
                       file_name="offshore_connection_audit_record.json", mime="application/json")

st.caption("Default values are illustrative only. Replace all inputs with approved project data and the governing design standard before use.")
