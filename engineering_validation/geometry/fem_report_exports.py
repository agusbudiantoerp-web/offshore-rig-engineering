"""Portable PDF, XLSX and DOCX exports for FEM load-case and stress results."""
from __future__ import annotations
from io import BytesIO
from datetime import datetime, timezone
import json


def _rows(results, diagrams, stresses):
    stress_by_case={k:{x["member_id"]:x for x in v} for k,v in stresses.items()}
    diag_by_case={k:{x["member_id"]:x for x in v} for k,v in diagrams.items()}
    out=[]
    for r in results:
        cid=str(r["case_id"])
        for m in r["member_responses"]:
            mid=str(m["member_id"]); d=diag_by_case.get(cid,{}).get(mid,{})
            s=stress_by_case.get(cid,{}).get(mid,{})
            out.append({"case_id":cid,"member_id":mid,
                "N_start_N":m["end_actions_local_N_Nm"][0],"N_end_N":m["end_actions_local_N_Nm"][6],
                "max_abs_N_N":max((abs(x) for x in d.get("N_N",[])),default=0),
                "max_abs_Vy_N":max((abs(x) for x in d.get("Vy_N",[])),default=0),
                "max_abs_Vz_N":max((abs(x) for x in d.get("Vz_N",[])),default=0),
                "max_abs_T_Nm":max((abs(x) for x in d.get("T_Nm",[])),default=0),
                "max_abs_My_Nm":max((abs(x) for x in d.get("My_Nm",[])),default=0),
                "max_abs_Mz_Nm":max((abs(x) for x in d.get("Mz_Nm",[])),default=0),
                "max_abs_normal_stress_MPa":max(d.get("max_abs_normal_stress_Pa",[0]))/1e6,
                "max_shear_stress_MPa":max(d.get("estimated_max_shear_stress_Pa",[0]))/1e6,
                "max_von_mises_MPa":max(d.get("max_von_mises_Pa",[0]))/1e6,
                "max_abs_normal_stress_MPa":max(d.get("max_abs_normal_stress_Pa",[0]))/1e6})
    return out



def _end_action_rows(results, diagrams):
    """Return recovered start/end section resultants for explicit report traceability."""
    rows=[]
    components=(("N_N","N_N"),("Vy_N","Vy_N"),("Vz_N","Vz_N"),
                ("T_Nm","T_Nm"),("My_Nm","My_Nm"),("Mz_Nm","Mz_Nm"))
    for result in results:
        case_id=str(result["case_id"])
        for diagram in diagrams.get(case_id,[]):
            for end_name,index in (("START",0),("END",-1)):
                row={"case_id":case_id,"member_id":str(diagram["member_id"]),
                     "end":end_name,"x_m":float(diagram["x_m"][index])}
                for key,label in components:
                    row[label]=float(diagram[key][index])
                rows.append(row)
    return rows


def export_fem_xlsx(model, results, diagrams, stresses, combination=None, circumferential_stress=None) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb=Workbook(); ws=wb.active; ws.title="Summary"
    ws.append(["FEM STRUCTURAL RESPONSE REPORT"])
    ws.append(["Generated UTC",datetime.now(timezone.utc).isoformat()])
    ws.append(["Model schema",str(model.get("schema_version","unknown"))])
    ws.append(["Engineering status","REVIEW REQUIRED"])
    ws.append(["Solver scope","Linear elastic 3D Euler-Bernoulli frame; beam-section stress estimates"])
    ws.append([])
    rows=_rows(results,diagrams,stresses)
    headers=list(rows[0]) if rows else ["case_id","member_id"]
    detail=wb.create_sheet("Member Results"); detail.append(headers)
    for row in rows: detail.append([row.get(h) for h in headers])
    stations=wb.create_sheet("Force Diagrams")
    stations.append(["case_id","member_id","station","x_over_L","x_m","N_N","Vy_N","Vz_N","T_Nm","My_Nm","Mz_Nm","max_normal_MPa","max_shear_MPa","von_mises_MPa"])
    for cid,items in diagrams.items():
        for item in items:
            for i,x in enumerate(item["x_m"]):
                stations.append([cid,item["member_id"],i,item["x_over_L"][i],x,item["N_N"][i],item["Vy_N"][i],item["Vz_N"][i],item["T_Nm"][i],item["My_Nm"][i],item["Mz_Nm"][i],item["max_abs_normal_stress_Pa"][i]/1e6,item["estimated_max_shear_stress_Pa"][i]/1e6,item["max_von_mises_Pa"][i]/1e6])
    end_sheet=wb.create_sheet("End Actions")
    end_headers=["case_id","member_id","end","x_m","N_N","Vy_N","Vz_N","T_Nm","My_Nm","Mz_Nm"]
    end_sheet.append(end_headers)
    for row in _end_action_rows(results,diagrams):
        end_sheet.append([row.get(key) for key in end_headers])
    if circumferential_stress:
        section=wb.create_sheet("Circumferential Stress")
        section.append(["Selected PIPE circumferential stress · REVIEW REQUIRED"])
        metadata=(("case_id",circumferential_stress.get("case_id")),
            ("member_id",circumferential_stress.get("member_id")),
            ("station_index",circumferential_stress.get("station_index")),
            ("longitudinal_position_m",circumferential_stress.get("x_m")),
            ("station_count",circumferential_stress.get("station_count")),
            ("axial_force_N",circumferential_stress.get("axial_force_N")),
            ("My_Nm",circumferential_stress.get("My_Nm")),
            ("Mz_Nm",circumferential_stress.get("Mz_Nm")),
            ("Vy_N",circumferential_stress.get("Vy_N")),
            ("Vz_N",circumferential_stress.get("Vz_N")),
            ("T_Nm",circumferential_stress.get("T_Nm")),
            ("internal_pressure_Pa",circumferential_stress.get("internal_pressure_pa",0.0)),
            ("external_pressure_Pa",circumferential_stress.get("external_pressure_pa",0.0)),
            ("pressure_input_basis",circumferential_stress.get("pressure_input_basis","UNSPECIFIED")),
            ("net_internal_pressure_Pa",circumferential_stress.get("net_internal_pressure_Pa",0.0)),
            ("max_tensile_longitudinal_stress_Pa",circumferential_stress.get("max_tensile_longitudinal_stress_Pa")),
            ("max_compressive_longitudinal_stress_Pa",circumferential_stress.get("max_compressive_longitudinal_stress_Pa")),
            ("hoop_normal_stress_Pa",circumferential_stress.get("hoop_normal_stress_Pa")),
            ("max_von_mises_normal_stress_only_Pa",circumferential_stress.get("max_von_mises_normal_stress_only_Pa")),
            ("max_von_mises_normal_stress_only_station_index",circumferential_stress.get("max_von_mises_normal_stress_only_station_index")),
            ("max_von_mises_with_pipe_shear_Pa",circumferential_stress.get("max_von_mises_with_pipe_shear_Pa")),
            ("max_von_mises_with_pipe_shear_station_index",circumferential_stress.get("max_von_mises_with_pipe_shear_station_index")),
            ("max_abs_transverse_shear_Pa",circumferential_stress.get("max_abs_transverse_shear_Pa")),
            ("torsional_shear_Pa",circumferential_stress.get("torsional_shear_Pa")),
            ("classification",circumferential_stress.get("classification")),
            ("engineering_status",circumferential_stress.get("engineering_status","REVIEW REQUIRED")))
        for key,value in metadata: section.append([key,value])
        section.append([])
        keys=("station_index","theta_rad","y_m","z_m","sigma_axial_Pa",
            "sigma_bending_My_Pa","sigma_bending_Mz_Pa","sigma_longitudinal_Pa","sigma_hoop_Pa",
            "von_mises_normal_stress_only_Pa","tau_transverse_Pa","tau_torsion_Pa",
            "tau_total_Pa","von_mises_with_pipe_shear_Pa")
        section.append(list(keys))
        for row in circumferential_stress.get("stations",[]): section.append([row.get(key) for key in keys])
    for sheet in wb.worksheets:
        sheet.freeze_panes="A2"; sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:
            cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="26364A")
        for col in sheet.columns:
            letter=get_column_letter(col[0].column)
            sheet.column_dimensions[letter].width=min(34,max(12,max(len(str(c.value or "")) for c in col)+2))
    bio=BytesIO(); wb.save(bio); return bio.getvalue()


def export_fem_docx(model, results, diagrams, stresses, combination=None, circumferential_stress=None) -> bytes:
    from docx import Document
    from docx.shared import Inches, Pt
    doc=Document(); doc.add_heading("FEM Structural Response Report",0)
    doc.add_paragraph("Engineering status: REVIEW REQUIRED")
    doc.add_paragraph(f"Generated UTC: {datetime.now(timezone.utc).isoformat()}")
    doc.add_paragraph(f"Canonical model schema: {model.get('schema_version','unknown')}")
    doc.add_heading("Analysis scope and limitations",1)
    doc.add_paragraph("Linear elastic 3D Euler-Bernoulli frame model. Spanwise resultants are recovered from end actions and sampled consistent distributed loads. Normal stress uses elastic extreme-fibre axial+bending; transverse shear is approximate and von Mises is an indicative beam-section estimate. This is not a shell/solid stress field, code check, fatigue assessment, or independent engineering approval.")
    doc.add_heading("Load case summary",1)
    for r in results:
        doc.add_heading(str(r["case_id"]),2)
        doc.add_paragraph(f"Free-DOF equilibrium residual ratio: {r.get('free_equilibrium_residual_ratio',0):.3e}")
        table=doc.add_table(rows=1, cols=5); table.style="Light Shading Accent 1"
        for cell,val in zip(table.rows[0].cells,["Member","Max |N| (N)","Max |My| (Nm)","Max |Mz| (Nm)","Max VM (MPa)"]): cell.text=val
        dmap={x["member_id"]:x for x in diagrams.get(str(r["case_id"]),[])}
        for mid,d in dmap.items():
            vals=[mid,f'{max(map(abs,d["N_N"])):.3g}',f'{max(map(abs,d["My_Nm"])):.3g}',f'{max(map(abs,d["Mz_Nm"])):.3g}',f'{max(d["max_von_mises_Pa"])/1e6:.3g}']
            for cell,val in zip(table.add_row().cells,vals): cell.text=val
        doc.add_heading("Recovered member end actions",2)
        end_table=doc.add_table(rows=1, cols=8); end_table.style="Light Shading Accent 1"
        for cell,val in zip(end_table.rows[0].cells,["Member","End","N (N)","Vy (N)","Vz (N)","T (Nm)","My (Nm)","Mz (Nm)"]): cell.text=val
        for row in _end_action_rows([r],diagrams):
            vals=[row["member_id"],row["end"],f'{row["N_N"]:.6g}',f'{row["Vy_N"]:.6g}',f'{row["Vz_N"]:.6g}',f'{row["T_Nm"]:.6g}',f'{row["My_Nm"]:.6g}',f'{row["Mz_Nm"]:.6g}']
            for cell,val in zip(end_table.add_row().cells,vals): cell.text=val
    if circumferential_stress:
        doc.add_heading("Selected PIPE circumferential stress · REVIEW REQUIRED",1)
        doc.add_paragraph(f"Case {circumferential_stress.get('case_id')} · Member {circumferential_stress.get('member_id')} · station {circumferential_stress.get('station_index')} · x = {circumferential_stress.get('x_m',0.0):.6g} m · N = {circumferential_stress.get('axial_force_N',0.0):.6g} N · My = {circumferential_stress.get('My_Nm',0.0):.6g} Nm · Mz = {circumferential_stress.get('Mz_Nm',0.0):.6g} Nm · Vy = {circumferential_stress.get('Vy_N',0.0):.6g} N · Vz = {circumferential_stress.get('Vz_N',0.0):.6g} N · T = {circumferential_stress.get('T_Nm',0.0):.6g} Nm · p_int = {circumferential_stress.get('internal_pressure_pa',0.0):.6g} Pa · p_ext = {circumferential_stress.get('external_pressure_pa',0.0):.6g} Pa · hoop = {circumferential_stress.get('hoop_normal_stress_Pa',0.0)/1e6:.6g} MPa · angular samples = {circumferential_stress.get('station_count')}")
        doc.add_paragraph(f"Pressure input basis: {circumferential_stress.get('pressure_input_basis','UNSPECIFIED')}. Pressure inputs are used only for section membrane stress and do not create additional FEM load effects.")
        doc.add_paragraph(f"Maximum normal-stress-only von Mises = {circumferential_stress.get('max_von_mises_normal_stress_only_Pa',0.0)/1e6:.6g} MPa at angular station {circumferential_stress.get('max_von_mises_normal_stress_only_station_index')}.")
        doc.add_paragraph(f"Maximum shear-inclusive PIPE von Mises estimate = {circumferential_stress.get('max_von_mises_with_pipe_shear_Pa',0.0)/1e6:.6g} MPa at angular station {circumferential_stress.get('max_von_mises_with_pipe_shear_station_index')}; maximum transverse shear = {circumferential_stress.get('max_abs_transverse_shear_Pa',0.0)/1e6:.6g} MPa; torsional shear = {circumferential_stress.get('torsional_shear_Pa',0.0)/1e6:.6g} MPa.")
        doc.add_paragraph("Signed elastic beam-section longitudinal stress and thin-wall hoop membrane estimate only; not shell/solid stress, local stress concentration, external-pressure collapse, or code resistance.")
        angular_rows=circumferential_stress.get("stations",[])
        stride=max(1,(len(angular_rows)+71)//72)
        table=doc.add_table(rows=1,cols=8); table.style="Light Shading Accent 1"
        for cell,value in zip(table.rows[0].cells,["theta (deg)","y (m)","z (m)","sigma longitudinal (MPa)","sigma hoop (MPa)","tau total (MPa)","VM normal-only (MPa)","VM with shear (MPa)"]): cell.text=value
        for row in angular_rows[::stride]:
            values=[f'{row["theta_rad"]*180.0/3.141592653589793:.2f}',f'{row["y_m"]:.5g}',f'{row["z_m"]:.5g}',f'{row["sigma_longitudinal_Pa"]/1e6:.5g}',f'{row["sigma_hoop_Pa"]/1e6:.5g}',f'{row["tau_total_Pa"]/1e6:.5g}',f'{row["von_mises_normal_stress_only_Pa"]/1e6:.5g}',f'{row["von_mises_with_pipe_shear_Pa"]/1e6:.5g}']
            for cell,value in zip(table.add_row().cells,values): cell.text=value
        doc.add_paragraph(f"Displayed {len(angular_rows[::stride])} of {len(angular_rows)} angular samples. Excel contains the complete selected-section distribution.")
    if combination:
        doc.add_heading("User-defined linear combination",1)
        doc.add_paragraph(json.dumps(combination.get("combination_factors",[])))
    bio=BytesIO(); doc.save(bio); return bio.getvalue()


def export_fem_pdf(model, results, diagrams, stresses, combination=None, circumferential_stress=None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    bio=BytesIO(); doc=SimpleDocTemplate(bio,pagesize=landscape(A4),rightMargin=28,leftMargin=28,topMargin=28,bottomMargin=28)
    styles=getSampleStyleSheet(); story=[Paragraph("FEM Structural Response Report",styles["Title"]),
        Paragraph("ENGINEERING STATUS: REVIEW REQUIRED",styles["Heading2"]),
        Paragraph(f"Generated UTC: {datetime.now(timezone.utc).isoformat()} · Model schema: {model.get('schema_version','unknown')}",styles["BodyText"]),
        Spacer(1,10),Paragraph("Scope: linear elastic 3D Euler-Bernoulli frame. Spanwise force recovery uses sampled distributed loads. Stress estimates are beam-section approximations, not shell/solid stresses or code resistance checks.",styles["BodyText"]),Spacer(1,12)]
    for r in results:
        cid=str(r["case_id"]); story.append(Paragraph(f"Load case: {cid}",styles["Heading2"]))
        table_data=[["Member","Max |N| N","Max |Vy| N","Max |Vz| N","Max |T| Nm","Max |My| Nm","Max |Mz| Nm","Max VM MPa"]]
        for d in diagrams.get(cid,[]):
            table_data.append([d["member_id"],f'{max(map(abs,d["N_N"])):.3g}',f'{max(map(abs,d["Vy_N"])):.3g}',f'{max(map(abs,d["Vz_N"])):.3g}',f'{max(map(abs,d["T_Nm"])):.3g}',f'{max(map(abs,d["My_Nm"])):.3g}',f'{max(map(abs,d["Mz_Nm"])):.3g}',f'{max(d["max_von_mises_Pa"])/1e6:.3g}'])
        table=Table(table_data,repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26364A")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.25,colors.grey),("FONTSIZE",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
        story.extend([table,Spacer(1,8),
            Paragraph("Recovered member end actions",styles["Heading3"])])
        end_data=[["Member","End","N (N)","Vy (N)","Vz (N)","T (Nm)","My (Nm)","Mz (Nm)"]]
        for row in _end_action_rows([r],diagrams):
            end_data.append([row["member_id"],row["end"],*[f'{row[key]:.3g}' for key in ("N_N","Vy_N","Vz_N","T_Nm","My_Nm","Mz_Nm")]])
        end_table=Table(end_data,repeatRows=1)
        end_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26364A")),
            ("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.25,colors.grey),
            ("FONTSIZE",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"MIDDLE")]))
        story.extend([end_table,Spacer(1,12)])
    if circumferential_stress:
        story.extend([Paragraph("Selected PIPE circumferential stress · REVIEW REQUIRED",styles["Heading2"]),
            Paragraph(f"Case {circumferential_stress.get('case_id')} · Member {circumferential_stress.get('member_id')} · station {circumferential_stress.get('station_index')} · x = {circumferential_stress.get('x_m',0.0):.6g} m · N = {circumferential_stress.get('axial_force_N',0.0):.6g} N · My = {circumferential_stress.get('My_Nm',0.0):.6g} Nm · Mz = {circumferential_stress.get('Mz_Nm',0.0):.6g} Nm · Vy = {circumferential_stress.get('Vy_N',0.0):.6g} N · Vz = {circumferential_stress.get('Vz_N',0.0):.6g} N · T = {circumferential_stress.get('T_Nm',0.0):.6g} Nm · p_int = {circumferential_stress.get('internal_pressure_pa',0.0):.6g} Pa · p_ext = {circumferential_stress.get('external_pressure_pa',0.0):.6g} Pa · hoop = {circumferential_stress.get('hoop_normal_stress_Pa',0.0)/1e6:.6g} MPa · samples = {circumferential_stress.get('station_count')}",styles["BodyText"]),
            Paragraph(f"Pressure input basis: {circumferential_stress.get('pressure_input_basis','UNSPECIFIED')}. Pressure inputs are used only for section membrane stress and do not create additional FEM load effects.",styles["BodyText"]),
            Paragraph(f"Maximum normal-stress-only von Mises = {circumferential_stress.get('max_von_mises_normal_stress_only_Pa',0.0)/1e6:.6g} MPa at angular station {circumferential_stress.get('max_von_mises_normal_stress_only_station_index')}.",styles["BodyText"]),
            Paragraph(f"Maximum shear-inclusive PIPE von Mises estimate = {circumferential_stress.get('max_von_mises_with_pipe_shear_Pa',0.0)/1e6:.6g} MPa at angular station {circumferential_stress.get('max_von_mises_with_pipe_shear_station_index')}; maximum transverse shear = {circumferential_stress.get('max_abs_transverse_shear_Pa',0.0)/1e6:.6g} MPa; torsional shear = {circumferential_stress.get('torsional_shear_Pa',0.0)/1e6:.6g} MPa.",styles["BodyText"]),
            Paragraph("Elastic beam-section longitudinal stress and thin-wall hoop membrane estimate only; not shell/solid stress, external-pressure collapse, or code resistance.",styles["BodyText"])])
        angular_rows=circumferential_stress.get("stations",[])
        stride=max(1,(len(angular_rows)+35)//36)
        data=[["theta (deg)","y (m)","z (m)","sigma longitudinal (MPa)","sigma hoop (MPa)","tau total (MPa)","VM normal-only (MPa)","VM with shear (MPa)"]]
        for row in angular_rows[::stride]: data.append([f'{row["theta_rad"]*180.0/3.141592653589793:.2f}',f'{row["y_m"]:.5g}',f'{row["z_m"]:.5g}',f'{row["sigma_longitudinal_Pa"]/1e6:.5g}',f'{row["sigma_hoop_Pa"]/1e6:.5g}',f'{row["tau_total_Pa"]/1e6:.5g}',f'{row["von_mises_normal_stress_only_Pa"]/1e6:.5g}',f'{row["von_mises_with_pipe_shear_Pa"]/1e6:.5g}'])
        table=Table(data,repeatRows=1)
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#26364A")),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.25,colors.grey),("FONTSIZE",(0,0),(-1,-1),7)]))
        story.extend([table,Paragraph(f"Displayed {len(data)-1} of {len(angular_rows)} angular samples.",styles["BodyText"]),Spacer(1,10)])
    if combination:
        story.append(Paragraph("User-defined linear combination",styles["Heading2"]))
        story.append(Paragraph(json.dumps(combination.get("combination_factors",[])),styles["BodyText"]))
    doc.build(story); return bio.getvalue()
