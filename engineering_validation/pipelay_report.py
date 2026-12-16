"""Calculation report exports for project-scoped pipelay workflows."""
from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Any


def build_pipelay_ga_report_pdf(
    result: dict[str, Any],
    project_register: dict[str, Any] | None = None,
) -> bytes:
    """Build an auditable PDF summary; never label screening as code approval."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
            KeepTogether,
        )
    except ImportError as exc:
        raise RuntimeError("Install reportlab to export the pipelay calculation PDF.") from exc

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
        topMargin=15*mm, bottomMargin=15*mm,
        title="Ocean Intella — Pipelay GA Calculation Record",
        author="Ocean Intella",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="OIHeading", parent=styles["Title"], alignment=TA_CENTER,
        fontSize=16, leading=19, spaceAfter=6*mm,
    ))
    styles.add(ParagraphStyle(
        name="OISmall", parent=styles["BodyText"], fontSize=8, leading=10,
    ))
    story = [
        Paragraph("OCEAN INTELLA — PIPELAY OPTIMIZATION CALCULATION RECORD", styles["OIHeading"]),
        Paragraph("<b>ASSESSMENT STATUS: REVIEW REQUIRED</b>", styles["Heading2"]),
        Paragraph(
            "This report records a project-scoped genetic-algorithm search using the "
            "preserved legacy static pipelay solver through its validated input adapter. "
            "It is a preliminary screening record, not a code-compliance certificate, "
            "design approval, or authorization for offshore operations.",
            styles["BodyText"],
        ),
        Spacer(1, 4*mm),
    ]

    project = result.get("project", {})
    if project_register:
        shared = project_register.get("project", {})
        project_name = shared.get("name", project.get("project_id", "Not recorded"))
        project_code = shared.get("code", "")
        phase = shared.get("phase", "")
        domains = ", ".join(shared.get("engineering_domains", []))
    else:
        project_name = project.get("project_id", "Not recorded")
        project_code, phase, domains = "", "", ""

    rows = [
        ["Project", str(project_name)],
        ["Project code", str(project_code or "Not supplied")],
        ["Project phase", str(phase or "Not supplied")],
        ["Engineering domains", str(domains or "Not recorded")],
        ["Project ID in solver run", str(project.get("project_id", "Not recorded"))],
        ["Run ID", str(result.get("run_id", "Not recorded"))],
        ["Input revision", str(project.get("revision", "Not recorded"))],
    ]
    story.extend([
        Paragraph("1. Project and run identity", styles["Heading2"]),
        Table(rows, colWidths=[48*mm, 128*mm], style=TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
            ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("FONTSIZE", (0,0), (-1,-1), 8),
            ("LEFTPADDING", (0,0), (-1,-1), 5),
            ("RIGHTPADDING", (0,0), (-1,-1), 5),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
        ])),
        Spacer(1, 4*mm),
        Paragraph("2. Optimization objective and constraints", styles["Heading2"]),
    ])
    objective = result.get("objective", {})
    constraints = result.get("constraints", {})
    objective_rows = [
        ["Objective", str(objective.get("name", "Not recorded"))],
        ["Objective unit", str(objective.get("unit", "Not recorded"))],
        ["Best fitness", str(objective.get("best_fitness_kN", "Not available"))],
        ["Best top tension", str(objective.get("best_top_tension_kN", "Not available"))],
        ["Touchdown stress ratio range", f"{constraints.get('touchdown_stress_ratio_min')} – {constraints.get('touchdown_stress_ratio_max')}"],
        ["Barge stress ratio maximum", str(constraints.get("barge_stress_ratio_max"))],
        ["Penalty multiplier", str(constraints.get("penalty_multiplier"))],
    ]
    story.append(Table(objective_rows, colWidths=[58*mm, 118*mm], style=TableStyle([
        ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("3. Project pipe and environmental inputs", styles["Heading2"])])
    input_rows = [["Input", "Value", "Unit / convention"]]
    units = {
        "ODs":"mm", "ts":"mm", "Es":"GPa", "SMYS":"MPa",
        "rho_s":"kg/m³", "tFBE":"mm", "rhoFBE":"kg/m³",
        "tconc":"mm", "rho_conc":"kg/m³", "d":"m",
        "rho_sea":"kg/m³", "mu_roller":"dimensionless",
    }
    for key, value in project.items():
        if key != "project_id":
            input_rows.append([key, str(value), units.get(key, "")])
    story.append(Table(input_rows, colWidths=[60*mm, 48*mm, 68*mm], repeatRows=1, style=TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
        ("FONTSIZE", (0,0), (-1,-1), 7),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("4. Best candidate", styles["Heading2"])])
    candidate = result.get("best_candidate", {})
    variables = candidate.get("variables", {})
    search_rows = [["Variable", "Best value", "Unit"]]
    units_by_name = {item["name"]: item["unit"] for item in result.get("search_parameters", [])}
    for key, value in variables.items():
        search_rows.append([key, f"{float(value):.8g}", units_by_name.get(key, "")])
    solver_output = candidate.get("solver_output", {})
    if solver_output:
        search_rows.extend([
            ["Top tension", f"{solver_output.get('top_tension_kN', 0):.8g}", "kN"],
            ["Touchdown stress ratio", f"{solver_output.get('touchdown_stress_ratio', 0):.8g}", "—"],
            ["Barge steel stress ratio", f"{solver_output.get('barge_steel_stress_ratio', 0):.8g}", "—"],
            ["Legacy screening feasible", str(candidate.get("feasible_under_legacy_screen")), "—"],
        ])
    story.append(Table(search_rows, colWidths=[65*mm, 60*mm, 51*mm], repeatRows=1, style=TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("5. Optimizer configuration and provenance", styles["Heading2"])])
    config = result.get("optimizer", {})
    config_rows = [["Setting", "Value"]] + [[str(k), str(v)] for k, v in config.items()]
    config_rows += [["Evaluations", str(result.get("evaluation_count", "Not recorded"))]]
    manifest = result.get("source_manifest", {})
    config_rows += [["Legacy static solver", str(manifest.get("static_solver", ""))]]
    config_rows += [["Legacy GA source", str(manifest.get("legacy_ga_source", ""))]]
    config_rows += [["Elitism helper", str(manifest.get("elitism_helper", ""))]]
    config_rows += [["Governing equations modified", str(manifest.get("legacy_equations_modified", "Unknown"))]]
    story.append(Table(config_rows, colWidths=[65*mm, 111*mm], style=TableStyle([
        ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
        ("FONTSIZE", (0,0), (-1,-1), 7),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("6. Engineering limitations and review", styles["Heading2"])])
    for item in result.get("limitations", []):
        story.append(Paragraph("• " + escape(str(item)), styles["OISmall"]))
    story.append(Spacer(1, 3*mm))
    story.append(Paragraph(
        "<b>Required before engineering use:</b> verify project-issued pipe/coating and "
        "environmental inputs; confirm the applicable friction direction and free-body "
        "derivation; independently validate the inherited static equations and stress "
        "ratios; confirm project design basis and acceptance criteria; obtain qualified "
        "independent engineering review.",
        styles["BodyText"],
    ))
    doc.build(story)
    return buffer.getvalue()
