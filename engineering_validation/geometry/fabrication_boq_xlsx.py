"""Preliminary four-sheet Excel export for assembly and material take-off."""
from __future__ import annotations

from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def build_preliminary_boq_xlsx(result: dict, *, source_model_signature: str,
                               project_name: str = "OFFSHORE STRUCTURE",
                               drawing_number: str = "FAB-BOQ-001",
                               revision: str = "A") -> bytes:
    """Build a traceable workbook; all lengths and masses remain preliminary."""
    wb = Workbook()
    sheets = [
        ("Assembly Register", result["assembly_breakdown"]["assemblies"]),
        ("Member Schedule", result["member_schedule"]),
        ("Material BOQ", result["boq"]),
    ]
    for index, (title, rows) in enumerate(sheets):
        sheet = wb.active if index == 0 else wb.create_sheet(title)
        sheet.title = title
        if rows:
            headers = list(rows[0].keys())
            sheet.append(headers)
            for row in rows:
                sheet.append([
                    str(row.get(key, "")) if isinstance(row.get(key), (list, tuple, dict))
                    else row.get(key, "") for key in headers
                ])
        else:
            sheet.append(["No records"])
    basis = wb.create_sheet("Calculation Basis")
    basis.append(["Field", "Value"])
    rows = [
        ("Project", project_name), ("Drawing number", drawing_number),
        ("Revision", revision), ("Status", result.get("status", "REVIEW REQUIRED")),
        ("Source model SHA-256", source_model_signature),
        ("Member quantity", result["totals"]["member_count"]),
        ("Assigned member quantity", result["totals"]["assigned_member_count"]),
        ("Unassigned member quantity", result["totals"]["unassigned_member_count"]),
        ("Total centreline length (m)", result["totals"]["total_centreline_length_m"]),
        ("Estimated mass (kg)", result["totals"]["estimated_total_mass_kg"]),
        ("Length basis", "3D node-to-node Euclidean centreline length; NOT fabrication cut length."),
        ("PIPE area", "Nominal annulus: pi/4 * (OD^2 - ID^2)."),
        ("BOX/RHS/SHS area", "Sharp-corner hollow rectangle; corner radii and mill tolerances excluded."),
        ("Density", "Profile density when supplied; otherwise 7850 kg/m3."),
        ("Mass", "Nominal section area * centreline length * material density."),
        ("Excluded quantities", "Cut length, bevel, cope, saddle, root gap, weld length/volume/consumable, coating, wastage, stock allowance and tolerances are NOT calculated."),
        ("Release restriction", "PRELIMINARY / REVIEW REQUIRED / NOT FOR FABRICATION, PROCUREMENT OR IFC."),
    ]
    rows.extend(("Limitation", note) for note in result.get("limitations", []))
    for row in rows:
        basis.append(list(row))
    for sheet in wb.worksheets:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="174F70")
        for col in sheet.columns:
            lengths = [len(str(cell.value or "")) for cell in col]
            sheet.column_dimensions[get_column_letter(col[0].column)].width = min(max(max(lengths, default=10) + 2, 12), 52)
    stream = BytesIO()
    wb.save(stream)
    return stream.getvalue()
