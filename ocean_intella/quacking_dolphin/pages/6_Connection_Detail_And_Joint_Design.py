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
from reportlab.pdfgen import canvas

from engineering_validation.connection_design import (
    BoltedConnection, ConnectionLoads, WeldedConnection,
    calculate_bolted_connection, calculate_welded_connection,
)
from engineering_validation.standards_registry import METHODS, list_standards, resolve_design_basis
from engineering_validation.connection_geometry_3d import build_connection_geometry

st.set_page_config(page_title="Connection Detail & Joint Design", page_icon="🔩", layout="wide")
st.title("🔩 Connection Detail & Joint Design")
st.caption("Bolted connection · Fixed welded connection · Preliminary screening · SI units")
st.warning(
    "All results are preliminary screening only. This page does not establish code compliance, "
    "structural adequacy, fabrication acceptance or offshore fitness for purpose. Every result "
    "remains REVIEW REQUIRED pending independent qualified engineering verification."
)

_context_connection_type = st.session_state.get("connection_context_type", "BOLTED")
kind = st.radio(
    "Connection method",
    ["Bolted connection", "Welded connection — fixed"],
    index=0 if _context_connection_type == "BOLTED" else 1,
    horizontal=True,
)
st.session_state["connection_context_type"] = (
    "BOLTED" if kind == "Bolted connection" else "WELDED_FIXED"
)
st.session_state["jacket_3d_connection_type"] = (
    "Bolted connection" if kind == "Bolted connection" else "Welded fixed connection"
)
context_joint_id = st.session_state.get("connection_context_joint_id", "")
context_member_ids = st.session_state.get("connection_context_member_ids", [])
context_joint_xyz = st.session_state.get("connection_context_joint_xyz_m")
if context_joint_id:
    st.session_state["jacket_3d_selected_joint"] = context_joint_id
st.subheader("0 · Project and joint traceability")
if context_joint_id:
    st.success(
        f"3D jacket context loaded · Joint {context_joint_id} · "
        f"{len(context_member_ids)} connected members."
    )
    if context_joint_xyz:
        st.caption(
            "Global joint coordinates (m): "
            + ", ".join(f"{value:.3f}" for value in context_joint_xyz)
        )
    if st.session_state.get("connection_context_member_data"):
        st.markdown("**Members connected at selected jacket joint**")
        st.json(st.session_state["connection_context_member_data"])
meta1, meta2, meta3 = st.columns(3)
with meta1:
    project_ref = st.text_input("Project / package reference", value="DEMO-PROJECT")
with meta2:
    joint_ref = st.text_input("Joint / connection ID", value=context_joint_id or "JNT-001")
with meta3:
    member_ref = st.text_input("Connected member IDs", value=" / ".join(context_member_ids) if context_member_ids else "MEMBER-A / MEMBER-B")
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
        pitch = st.number_input("Bolt row pitch (mm)", min_value=1.0, value=70.0, step=1.0)
        gauge = st.number_input("Bolt column gauge (mm)", min_value=1.0, value=70.0, step=1.0)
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

st.subheader("3 · Parametric connection dimensions")
dim1, dim2, dim3 = st.columns(3)
with dim1:
    plate_width = st.number_input("Connection plate width (mm)", min_value=50.0, value=180.0 if kind == "Bolted connection" else 240.0, step=10.0)
with dim2:
    plate_height = st.number_input("Connection plate height (mm)", min_value=50.0, value=300.0 if kind == "Bolted connection" else 180.0, step=10.0)
with dim3:
    weld_return = st.number_input("Weld end return (mm)", min_value=0.0, value=0.0, step=5.0, disabled=(kind == "Bolted connection"))
st.caption("The local 3D model is generated from these dimensions and the bolt/weld inputs. It is a conceptual geometry preview, not a fabrication or certified joint model.")

st.subheader("4 · Dimensioned connection schematic")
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
st.caption("2D schematic is conceptual. The 3D preview below uses the entered plate, bolt and weld dimensions.")

st.subheader("5 · Parametric 3D connection detail")
try:
    if kind == "Bolted connection":
        geometry = build_connection_geometry(
            "BOLTED", plate_width, plate_height, plate_t,
            bolt_rows=int(bolt_rows), bolt_columns=int(bolt_columns),
            bolt_pitch_mm=pitch, bolt_gauge_mm=gauge,
            bolt_edge_mm=edge, bolt_diameter_mm=bolt_d,
        )
    else:
        geometry = build_connection_geometry(
            "WELDED_FIXED", plate_width, plate_height, plate_t,
            weld_leg_mm=weld_leg, weld_end_return_mm=weld_return,
            effective_weld_length_mm=weld_length,
        )
    st.session_state["connection_context_geometry"] = geometry
    st.session_state["connection_context_geometry_joint_id"] = context_joint_id or joint_ref
    w, h, t = plate_width / 2.0, plate_height / 2.0, plate_t / 2.0
    vertices = [
        (-w, -h, -t), (w, -h, -t), (w, h, -t), (-w, h, -t),
        (-w, -h, t), (w, -h, t), (w, h, t), (-w, h, t),
    ]
    faces = [
        (0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
        (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
        (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0),
    ]
    fig3d = go.Figure()
    fig3d.add_trace(go.Mesh3d(
        x=[v[0] for v in vertices], y=[v[1] for v in vertices], z=[v[2] for v in vertices],
        i=[f[0] for f in faces], j=[f[1] for f in faces], k=[f[2] for f in faces],
        color="#64748b", opacity=0.72, name="Connection plate",
        hovertemplate=f"Plate {plate_width:.0f} × {plate_height:.0f} × {plate_t:.1f} mm<extra></extra>",
    ))
    if kind == "Bolted connection":
        for index, (bx, by) in enumerate(geometry["bolt_centres_xy_mm"], start=1):
            fig3d.add_trace(go.Scatter3d(
                x=[bx, bx], y=[by, by], z=[-t * 1.8, t * 1.8],
                mode="lines", line={"color": "#d6a843", "width": 9},
                name="Bolt shank" if index == 1 else None,
                showlegend=(index == 1),
                hovertemplate=f"Bolt {index} · Ø{bolt_d:.1f} mm<extra></extra>",
            ))
            fig3d.add_trace(go.Scatter3d(
                x=[bx], y=[by], z=[t * 1.8], mode="markers",
                marker={"size": 9, "color": "#e5e7eb", "symbol": "circle",
                        "line": {"color": "#334155", "width": 2}},
                name="Bolt head" if index == 1 else None,
                showlegend=(index == 1),
                hovertemplate=f"Bolt head {index}<extra></extra>",
            ))
    else:
        for index, path_xy in enumerate(geometry["weld_paths_xy_mm"], start=1):
            fig3d.add_trace(go.Scatter3d(
                x=[p[0] for p in path_xy], y=[p[1] for p in path_xy],
                z=[t + weld_leg * 0.35, t + weld_leg * 0.35], mode="lines",
                line={"color": "#f97316", "width": max(5, weld_leg)},
                name="Weld bead path" if index == 1 else None,
                showlegend=(index == 1),
                hovertemplate=f"Weld path {index} · leg {weld_leg:.1f} mm<extra></extra>",
            ))
    fig3d.update_layout(
        height=520, margin=dict(l=0, r=0, t=30, b=0),
        scene={
            "xaxis_title": "Width X (mm)", "yaxis_title": "Height Y (mm)",
            "zaxis_title": "Thickness Z (mm)", "aspectmode": "data",
        },
        legend={"orientation": "h"},
    )
    st.plotly_chart(fig3d, use_container_width=True)
    st.download_button(
        "Export interactive 3D connection detail (HTML)",
        data=fig3d.to_html(full_html=True, include_plotlyjs="cdn"),
        file_name=f"{joint_ref or 'connection'}_3d_detail.html",
        mime="text/html",
    )
    st.json({
        "connection_type": geometry["connection_type"],
        "plate": geometry["plate"],
        "bolt_centres_xy_mm": geometry["bolt_centres_xy_mm"],
        "weld_paths_xy_mm": geometry["weld_paths_xy_mm"],
        "visualization_only": True,
    })
except ValueError as exc:
    geometry = None
    st.error(f"3D geometry validation: {exc}")

if st.button("Run connection screening calculation", type="primary"):
    try:
        if geometry is None:
            raise ValueError("Correct the connection geometry before running the calculation.")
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
        result["connection_geometry"] = geometry
        result["selected_joint_context"] = {
            "joint_id": context_joint_id or joint_ref,
            "global_coordinates_m": context_joint_xyz,
            "connected_member_ids": context_member_ids,
        }
        result["traceability"] = {
            "project_reference": project_ref,
            "joint_reference": joint_ref,
            "connected_member_ids": member_ref,
            "selected_joint_context": result["selected_joint_context"],
            "connection_geometry": geometry,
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

    def make_detail_pdf(payload: dict, detail_geometry: dict) -> bytes:
        buffer = BytesIO()
        page = canvas.Canvas(buffer, pagesize=A4)
        page.setTitle("Conceptual Offshore Connection Detail")
        page.setFont("Helvetica-Bold", 15)
        page.drawString(42, 800, "OFFSHORE RIG — CONNECTION DETAIL")
        page.setFont("Helvetica-Bold", 10)
        page.drawString(42, 780, "CONCEPTUAL DETAIL ONLY · REVIEW REQUIRED · NOT FOR FABRICATION")
        page.setFont("Helvetica", 9)
        page.drawString(42, 758, f"Joint: {payload['traceability']['joint_reference']}")
        page.drawString(42, 744, f"Members: {payload['traceability']['connected_member_ids']}")
        plate = detail_geometry["plate"]
        pw, ph = float(plate["width_mm"]), float(plate["height_mm"])
        scale = min(420.0 / pw, 390.0 / ph)
        draw_w, draw_h = pw * scale, ph * scale
        x0, y0 = (A4[0] - draw_w) / 2.0, 330.0 - draw_h / 2.0
        page.setLineWidth(1.5)
        page.rect(x0, y0, draw_w, draw_h, stroke=1, fill=0)
        page.setFont("Helvetica", 9)
        page.drawCentredString(A4[0] / 2.0, y0 - 22, f"Plate width = {pw:.1f} mm")
        page.saveState()
        page.translate(x0 - 22, y0 + draw_h / 2.0)
        page.rotate(90)
        page.drawCentredString(0, 0, f"Plate height = {ph:.1f} mm")
        page.restoreState()
        if detail_geometry["connection_type"] == "BOLTED":
            page.setFillColor(colors.HexColor("#d6a843"))
            for bx, by in detail_geometry["bolt_centres_xy_mm"]:
                page.circle(x0 + bx * scale, y0 + by * scale, max(3.0, detail_geometry["bolt_diameter_mm"] * scale / 2.0), stroke=1, fill=1)
            page.setFillColor(colors.black)
            page.drawString(42, 220, f"BOLTED · {detail_geometry['bolt_rows']} rows × {detail_geometry['bolt_columns']} columns · Ø{detail_geometry['bolt_diameter_mm']:.1f} mm")
            page.drawString(42, 204, f"Pitch {pitch:.1f} mm · Gauge {gauge:.1f} mm · Edge distance {edge:.1f} mm")
        else:
            page.setStrokeColor(colors.HexColor("#f97316"))
            page.setLineWidth(max(2.0, detail_geometry["weld_leg_mm"] * 0.45))
            for path_xy in detail_geometry["weld_paths_xy_mm"]:
                page.line(
                    x0 + path_xy[0][0] * scale, y0 + path_xy[0][1] * scale,
                    x0 + path_xy[1][0] * scale, y0 + path_xy[1][1] * scale,
                )
            page.setStrokeColor(colors.black)
            page.setLineWidth(1)
            page.drawString(42, 220, f"WELDED FILLET · leg {detail_geometry['weld_leg_mm']:.1f} mm")
            page.drawString(42, 204, f"Effective weld path length = {detail_geometry['effective_weld_length_mm']:.1f} mm")
        page.drawString(42, 174, f"Plate thickness = {plate['thickness_mm']:.1f} mm")
        page.drawString(42, 150, "This drawing is generated from the current workbench inputs.")
        page.drawString(42, 134, "It is not a fabrication drawing, code check, or engineering approval.")
        page.drawString(42, 118, "Verify actual member intersection, eccentricity, tolerances, access and load path.")
        page.showPage()
        page.save()
        return buffer.getvalue()

    st.download_button(
        "Download conceptual connection detail drawing PDF",
        data=make_detail_pdf(result, result["connection_geometry"]),
        file_name="offshore_connection_detail_conceptual.pdf",
        mime="application/pdf",
    )
    st.download_button("Download calculation report PDF", data=make_pdf(result),
                       file_name="offshore_connection_calculation_report.pdf", mime="application/pdf")
    st.download_button("Download full calculation record JSON", data=json.dumps(result, indent=2),
                       file_name="offshore_connection_audit_record.json", mime="application/json")

st.caption("Default values are illustrative only. Replace all inputs with approved project data and the governing design standard before use.")
