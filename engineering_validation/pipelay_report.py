"""Calculation report exports for project-scoped pipelay workflows."""
from __future__ import annotations

from html import escape
from io import BytesIO
from typing import Any


def _reportlab():
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        return colors, A4, getSampleStyleSheet, ParagraphStyle, mm, SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError("Install reportlab to export the pipelay calculation PDF.") from exc


def build_pipelay_ga_report_pdf(
    result: dict[str, Any],
    project_register: dict[str, Any] | None = None,
) -> bytes:
    """Build an auditable PDF summary; never label screening as code approval."""
    (colors, A4, getSampleStyleSheet, ParagraphStyle, mm,
     SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle) = _reportlab()
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
        topMargin=15*mm, bottomMargin=15*mm,
        title="Ocean Intella — Pipelay GA Calculation Record", author="Ocean Intella",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="OIHeading", parent=styles["Title"], alignment=1,
                              fontSize=16, leading=19, spaceAfter=6*mm))
    styles.add(ParagraphStyle(name="OISmall", parent=styles["BodyText"], fontSize=8, leading=10))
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
    shared = (project_register or {}).get("project", {})
    project_name = shared.get("name", project.get("project_id", "Not recorded"))
    rows = [
        ["Project", str(project_name)],
        ["Project code", str(shared.get("code") or project.get("project_id", "Not supplied"))],
        ["Client", str(project.get("client", "Not supplied"))],
        ["Facility / installation", str(project.get("facility_type", "Not supplied"))],
        ["Project phase", str(project.get("project_phase") or shared.get("phase") or "Not supplied")],
        ["Project revision", str(project.get("project_revision") or shared.get("revision") or "Not supplied")],
        ["Engineering domains", str(project.get("engineering_domains") or ", ".join(shared.get("engineering_domains", [])))],
        ["Design basis reference", str(project.get("design_basis_reference", "Not supplied"))],
        ["Metocean reference", str(project.get("metocean_reference", "Not supplied"))],
        ["Input maturity", str(project.get("input_maturity", "Not supplied"))],
        ["Solver project ID", str(project.get("project_id", "Not recorded"))],
        ["Run ID", str(result.get("run_id", "Not recorded"))],
    ]
    story.extend([
        Paragraph("1. Project and run identity", styles["Heading2"]),
        Table(rows, colWidths=[48*mm, 128*mm], style=TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
            ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
            ("VALIGN", (0,0), (-1,-1), "TOP"), ("FONTSIZE", (0,0), (-1,-1), 8),
        ])),
        Spacer(1, 4*mm),
        Paragraph("2. Optimization objective and constraints", styles["Heading2"]),
    ])
    objective, constraints = result.get("objective", {}), result.get("constraints", {})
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
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey), ("FONTSIZE", (0,0), (-1,-1), 8),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("3. Project pipe and environmental inputs", styles["Heading2"])])
    units = {"ODs":"mm", "ts":"mm", "Es":"GPa", "SMYS":"MPa", "rho_s":"kg/m³",
             "tFBE":"mm", "rhoFBE":"kg/m³", "tconc":"mm", "rho_conc":"kg/m³",
             "d":"m", "rho_sea":"kg/m³", "mu_roller":"dimensionless"}
    input_rows = [["Input", "Value", "Unit / convention"]]
    input_rows += [[k, str(v), units.get(k, "")] for k, v in project.items() if k != "project_id"]
    story.append(Table(input_rows, colWidths=[60*mm, 48*mm, 68*mm], repeatRows=1, style=TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey), ("FONTSIZE", (0,0), (-1,-1), 7),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("4. Best candidate", styles["Heading2"])])
    candidate = result.get("best_candidate", {})
    units_by_name = {x["name"]: x["unit"] for x in result.get("search_parameters", [])}
    search_rows = [["Variable", "Best value", "Unit"]]
    for key, value in candidate.get("variables", {}).items():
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
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey), ("FONTSIZE", (0,0), (-1,-1), 8),
    ])))
    story.extend([Spacer(1, 4*mm), Paragraph("5. Optimizer configuration and provenance", styles["Heading2"])])
    config = result.get("optimizer", {})
    config_rows = [["Setting", "Value"]] + [[str(k), str(v)] for k, v in config.items()]
    config_rows += [["Evaluations", str(result.get("evaluation_count", "Not recorded"))]]
    manifest = result.get("source_manifest", {})
    for label, key in (
        ("Legacy static solver", "static_solver"),
        ("Static solver Git blob SHA", "static_solver_git_blob_sha"),
        ("Legacy GA source", "legacy_ga_source"),
        ("Legacy GA Git blob SHA", "legacy_ga_git_blob_sha"),
        ("Elitism helper", "elitism_helper"),
        ("Elitism helper Git blob SHA", "elitism_helper_git_blob_sha"),
        ("Governing equations modified", "legacy_equations_modified"),
    ):
        config_rows.append([label, str(manifest.get(key, ""))])
    story.append(Table(config_rows, colWidths=[65*mm, 111*mm], style=TableStyle([
        ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
        ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey), ("FONTSIZE", (0,0), (-1,-1), 7),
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


def build_slay_dynamic_report_pdf(
    result: dict[str, Any],
    project_register: dict[str, Any] | None = None,
) -> bytes:
    """Build a summary report for an executed original S-lay v8a notebook run."""
    (colors, A4, getSampleStyleSheet, ParagraphStyle, mm,
     SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle) = _reportlab()
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=16*mm, leftMargin=16*mm,
                            topMargin=15*mm, bottomMargin=15*mm,
                            title="Ocean Intella — S-lay Dynamic Calculation Record")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="OIHeading", parent=styles["Title"], alignment=1,
                              fontSize=15, leading=18, spaceAfter=6*mm))
    project = (project_register or {}).get("project", {})
    context = result.get("project_context", {})
    inputs = result.get("inputs", {})
    design_refs = context.get("design_basis_references", {})
    rows = [
        ["Project", str(context.get("project_name") or project.get("name", "Not registered"))],
        ["Project code", str(context.get("project_code") or project.get("code", "Not supplied"))],
        ["Client", str(context.get("client", "Not supplied"))],
        ["Facility / installation", str(context.get("facility_type", "Not supplied"))],
        ["Project phase / revision", f"{context.get('project_phase', '')} / {context.get('project_revision', '')}"],
        ["Engineering domains", ", ".join(context.get("engineering_domains", []))],
        ["Design basis reference", str(design_refs.get("design_basis", "Not supplied"))],
        ["Metocean reference", str(design_refs.get("metocean", "Not supplied"))],
        ["Input maturity", str(context.get("input_maturity", "Not supplied"))],
        ["Run ID", str(result.get("run_id", "Not recorded"))],
        ["Solver", str(result.get("solver_variant", "S-lay v8a"))],
        ["Source SHA-256", str(result.get("source_sha256", ""))],
        ["Solver success", str(result.get("solver_success"))],
        ["Solver message", str(result.get("solver_message", ""))],
        ["Segments", str(inputs.get("segments"))],
        ["Water depth", f"{inputs.get('water_depth_m')} m"],
        ["Submerged pipe mass / length", f"{inputs.get('submerged_pipe_mass_per_length_kg_m')} kg/m"],
        ["Initial horizontal tension", f"{inputs.get('initial_horizontal_tension_N')} N"],
        ["Simulation duration", f"{inputs.get('duration_s')} s"],
        ["State shape", str(result.get("state_shape"))],
        ["Peak recovered horizontal top force (full run)", f"{result.get('top_force_recovery_peak_horizontal_N', max(result.get('top_force_recovery_horizontal_N') or [0])):.6g} N"],
        ["Peak recovered horizontal top force (3.5–4.0 s)", f"{result.get('top_force_recovery_selected_interval_peak_horizontal_N', 'Not recorded')} N"],
        ["Top-force recovery method", str(result.get("dynamic_force_recovery_method", "Not recorded"))],
        ["Execution runtime", f"{result.get('execution_runtime_s', 0):.2f} s"],
        ["Equation cells modified", str(result.get("governing_equation_cells_modified"))],
    ]
    story = [
        Paragraph("OCEAN INTELLA — ROBOTIC S-LAY DYNAMIC CALCULATION RECORD", styles["OIHeading"]),
        Paragraph("<b>ASSESSMENT STATUS: REVIEW REQUIRED</b>", styles["Heading2"]),
        Paragraph(
            "This report records an execution of the original S-lay v8a notebook using "
            "an in-memory input adapter. It is not a validated installation analysis, "
            "design approval, or offshore operational authorization.",
            styles["BodyText"],
        ),
        Spacer(1, 4*mm),
        Table(rows, colWidths=[62*mm, 114*mm], style=TableStyle([
            ("BACKGROUND", (0,0), (0,-1), colors.whitesmoke),
            ("GRID", (0,0), (-1,-1), 0.35, colors.lightgrey),
            ("VALIGN", (0,0), (-1,-1), "TOP"), ("FONTSIZE", (0,0), (-1,-1), 7),
        ])),
        Spacer(1, 4*mm),
        Paragraph("<b>Post-processing correction:</b> acceleration recovery uses the actual "
                  "solve_ivp time intervals (diff(us.t)) and interval-midpoint timestamps. "
                  "This corrects the time discretization but does not independently validate "
                  "the inherited force reconstruction or physical model.", styles["BodyText"]),
        Spacer(1, 3*mm),
        Paragraph("Independent validation of the governing equations, input provenance, "
                  "boundary conditions, convergence, mesh sensitivity and time-step sensitivity "
                  "is still required.", styles["BodyText"]),
    ]
    doc.build(story)
    return buffer.getvalue()
