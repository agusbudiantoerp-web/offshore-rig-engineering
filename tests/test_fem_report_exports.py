import unittest
from io import BytesIO

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from engineering_validation.geometry.fem_report_exports import (
    export_fem_docx,
    export_fem_pdf,
    export_fem_xlsx,
)


def _fixture():
    model = {"schema_version": "report-export-test"}
    results = [{
        "case_id": "LC_PIPE",
        "free_equilibrium_residual_ratio": 0.0,
        "member_responses": [{
            "member_id": "PIPE-01",
            "end_actions_local_N_Nm": [100.0] * 12,
        }],
    }]
    diagram = {
        "member_id": "PIPE-01",
        "x_m": [0.0, 2.0],
        "x_over_L": [0.0, 1.0],
        "N_N": [100.0, 100.0],
        "Vy_N": [10.0, 10.0],
        "Vz_N": [20.0, 20.0],
        "T_Nm": [1.0, 1.0],
        "My_Nm": [30.0, 30.0],
        "Mz_Nm": [40.0, 40.0],
        "max_abs_normal_stress_Pa": [1e6, 1e6],
        "estimated_max_shear_stress_Pa": [2e5, 2e5],
        "max_von_mises_Pa": [1.2e6, 1.2e6],
    }
    diagrams = {"LC_PIPE": [diagram]}
    section = {
        "case_id": "LC_PIPE",
        "member_id": "PIPE-01",
        "station_index": 7,
        "x_m": 1.25,
        "axial_force_N": 100000.0,
        "My_Nm": 20000.0,
        "Mz_Nm": -15000.0,
        "Vy_N": 1200.0,
        "Vz_N": -800.0,
        "T_Nm": 500.0,
        "station_count": 8,
        "internal_pressure_pa": 1.2e6,
        "external_pressure_pa": 0.3e6,
        "pressure_input_basis": "MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE",
        "net_internal_pressure_Pa": 0.9e6,
        "max_tensile_longitudinal_stress_Pa": 1.5e6,
        "max_compressive_longitudinal_stress_Pa": -0.4e6,
        "hoop_normal_stress_Pa": 3e6,
        "max_von_mises_normal_stress_only_Pa": 3.2e6,
        "max_von_mises_normal_stress_only_station_index": 3,
        "max_von_mises_with_pipe_shear_Pa": 3.8e6,
        "max_von_mises_with_pipe_shear_station_index": 5,
        "max_abs_transverse_shear_Pa": 0.4e6,
        "torsional_shear_Pa": 0.2e6,
        "classification": "SIGNED_PIPE_SECTION_NORMAL_STRESS_DISTRIBUTION_NOT_CODE_CHECK",
        "engineering_status": "REVIEW REQUIRED",
        "stations": [{
            "station_index": i,
            "theta_rad": i * 0.7853981633974483,
            "y_m": 0.1,
            "z_m": 0.0,
            "sigma_axial_Pa": 1e6,
            "sigma_bending_My_Pa": 2e5,
            "sigma_bending_Mz_Pa": -1e5,
            "sigma_longitudinal_Pa": 1.1e6,
            "sigma_hoop_Pa": 3e6,
            "von_mises_normal_stress_only_Pa": 3.2e6,
            "tau_transverse_Pa": 0.3e6,
            "tau_torsion_Pa": 0.2e6,
            "tau_total_Pa": 0.5e6,
            "von_mises_with_pipe_shear_Pa": 3.8e6,
        } for i in range(8)],
    }
    return model, results, diagrams, {}, section


class FEMReportCircumferentialStressTests(unittest.TestCase):
    def test_xlsx_contains_selected_pipe_distribution_and_metadata(self):
        model, results, diagrams, stresses, section = _fixture()
        data = export_fem_xlsx(model, results, diagrams, stresses,
                               circumferential_stress=section)
        workbook = load_workbook(BytesIO(data), data_only=True)
        self.assertIn("Circumferential Stress", workbook.sheetnames)
        sheet = workbook["Circumferential Stress"]
        values = [cell.value for row in sheet.iter_rows() for cell in row]
        self.assertIn("PIPE-01", values)
        self.assertIn("REVIEW REQUIRED", values)
        self.assertIn(1.1e6, values)
        self.assertIn(3e6, values)
        self.assertIn("internal_pressure_Pa", values)
        self.assertIn("pressure_input_basis", values)
        self.assertIn("MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE", values)
        self.assertIn(1.2e6, values)
        self.assertIn("max_tensile_longitudinal_stress_Pa", values)
        self.assertIn("max_von_mises_normal_stress_only_Pa", values)
        self.assertIn(3.2e6, values)
        self.assertIn("von_mises_normal_stress_only_Pa", values)
        self.assertIn("max_von_mises_with_pipe_shear_Pa", values)
        self.assertIn("Vy_N", values)
        self.assertIn(1200.0, values)
        self.assertIn("Vz_N", values)
        self.assertIn(-800.0, values)
        self.assertIn("T_Nm", values)
        self.assertIn(500.0, values)
        self.assertIn(3.8e6, values)
        self.assertIn("tau_total_Pa", values)
        self.assertIn(-0.4e6, values)

    def test_docx_contains_selected_pipe_metadata_and_limitation(self):
        model, results, diagrams, stresses, section = _fixture()
        data = export_fem_docx(model, results, diagrams, stresses,
                               circumferential_stress=section)
        document = Document(BytesIO(data))
        text = "\\n".join(p.text for p in document.paragraphs)
        self.assertIn("Selected PIPE circumferential stress", text)
        self.assertIn("PIPE-01", text)
        self.assertIn("not shell/solid stress", text)
        self.assertIn("p_int = 1.2e+06 Pa", text)
        self.assertIn("MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE", text)
        self.assertIn("do not create additional", text)
        self.assertIn("hoop = 3 MPa", text)
        self.assertIn("Maximum normal-stress-only von Mises = 3.2 MPa", text)
        self.assertIn("Maximum shear-inclusive PIPE von Mises estimate = 3.8 MPa", text)
        self.assertIn("Vy = 1200 N", text)
        self.assertTrue(any("VM with shear" in cell.text
                            for table in document.tables for row in table.rows
                            for cell in row.cells))
        self.assertTrue(any("sigma longitudinal" in cell.text
                            for table in document.tables for row in table.rows
                            for cell in row.cells))

    def test_pdf_contains_selected_pipe_metadata_and_review_status(self):
        model, results, diagrams, stresses, section = _fixture()
        data = export_fem_pdf(model, results, diagrams, stresses,
                              circumferential_stress=section)
        text = "\\n".join(page.extract_text() or ""
                            for page in PdfReader(BytesIO(data)).pages)
        self.assertIn("Selected PIPE circumferential stress", text)
        self.assertIn("PIPE-01", text)
        self.assertIn("REVIEW REQUIRED", text)
        self.assertIn("external-pressure collapse", text)
        self.assertIn("p_int = 1.2e+06 Pa", text)
        self.assertIn("MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE", text)
        self.assertIn("MANUAL_USER_INPUT_NOT_LINKED_TO_HYDROSTATIC_LOAD_CASE", text)
        self.assertIn("Pressure inputs are used only for section membrane stress", text)
        self.assertIn("do not", text)
        self.assertIn("hoop = 3 MPa", text)
        self.assertIn("Maximum normal-stress-only von Mises = 3.2 MPa", text)
        self.assertIn("Maximum shear-inclusive PIPE von Mises estimate = 3.8 MPa", text)
        self.assertIn("Vy = 1200 N", text)
        self.assertIn("Vz = -800 N", text)
        self.assertIn("T = 500 Nm", text)
        self.assertIn("VM with shear", text)


if __name__ == "__main__":
    unittest.main()
