import math
import unittest
import xml.etree.ElementTree as ET

from engineering_validation.geometry.assembly_drawing_svg import generate_subassembly_arrangement_svg
from engineering_validation.geometry.fabrication_jacket_rules import suggest_jacket_assemblies
from engineering_validation.geometry.fabrication_assembly import (
    build_assembly_breakdown,
    generate_preliminary_boq,
    section_area_m2,
    suggest_assemblies_by_elevation_and_type,
)


def _sample():
    joints = [
        {"joint_id": "N1", "x_m": 0, "y_m": 0, "z_m": 0},
        {"joint_id": "N2", "x_m": 0, "y_m": 0, "z_m": 3},
        {"joint_id": "N3", "x_m": 4, "y_m": 0, "z_m": 3},
    ]
    members = [
        {"member_id": "M1", "member_type": "LEG", "start_joint": "N1", "end_joint": "N2",
         "profile_id": "P1", "section_shape": "PIPE", "outer_diameter_m": 1.0,
         "wall_thickness_m": 0.02, "material_grade": "S355"},
        {"member_id": "M2", "member_type": "HORIZONTAL", "start_joint": "N2", "end_joint": "N3",
         "profile_id": "P2", "section_shape": "BOX", "section_width_m": 0.4,
         "section_depth_m": 0.3, "wall_thickness_m": 0.02, "material_grade": "S355"},
    ]
    assemblies = [
        {"assembly_id": "A-LEG", "name": "Leg module", "sequence": 10},
        {"assembly_id": "A-BAY", "name": "Bay frame", "sequence": 20},
    ]
    return joints, members, assemblies, {"M1": "A-LEG", "M2": "A-BAY"}


class FabricationAssemblyTests(unittest.TestCase):
    def test_breakdown_preserves_source_member_ids_and_reports_unassigned(self):
        joints, members, assemblies, _ = _sample()
        result = build_assembly_breakdown(joints, members, assemblies, {"M1": "A-LEG"})
        self.assertEqual(result["assemblies"][0]["member_ids"], ["M1"])
        self.assertEqual(result["unassigned_member_ids"], ["M2"])
        self.assertEqual(result["assigned_member_count"], 1)
        self.assertEqual(result["status"], "REVIEW REQUIRED")


    def test_breakdown_reports_shared_joint_between_two_assemblies(self):
        joints, members, assemblies, _ = _sample()
        result = build_assembly_breakdown(
            joints, members, assemblies, {"M1": "A-LEG", "M2": "A-BAY"}
        )
        self.assertEqual(
            result["interface_joints"],
            [{"joint_id": "N2", "assembly_ids": ["A-BAY", "A-LEG"], "member_ids": ["M1", "M2"]}],
        )

    def test_breakdown_rejects_unknown_member_or_assembly(self):
        joints, members, assemblies, _ = _sample()
        with self.assertRaisesRegex(ValueError, "unknown members"):
            build_assembly_breakdown(joints, members, assemblies, {"M9": "A-LEG"})
        with self.assertRaisesRegex(ValueError, "unknown assemblies"):
            build_assembly_breakdown(joints, members, assemblies, {"M1": "A9"})

    def test_boq_calculates_lengths_area_and_mass_from_canonical_geometry(self):
        joints, members, assemblies, assignments = _sample()
        result = generate_preliminary_boq(joints, members, assemblies, assignments)
        self.assertEqual(result["totals"]["member_count"], 2)
        self.assertAlmostEqual(result["totals"]["total_centreline_length_m"], 7.0, places=12)
        pipe_area = math.pi / 4 * (1.0**2 - 0.96**2)
        box_area = 0.4 * 0.3 - 0.36 * 0.26
        expected_mass = (pipe_area * 3.0 + box_area * 4.0) * 7850.0
        self.assertAlmostEqual(result["totals"]["estimated_total_mass_kg"], expected_mass, places=8)
        self.assertEqual(len(result["boq"]), 2)
        self.assertTrue(all(row["quantity_basis"] == "MODEL GEOMETRY · PRELIMINARY" for row in result["boq"]))
        self.assertEqual(result["status"], "REVIEW REQUIRED")

    def test_section_area_rejects_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            section_area_m2({"section_shape": "PIPE", "outer_diameter_m": 0.04, "wall_thickness_m": 0.02})
        with self.assertRaises(ValueError):
            section_area_m2({"section_shape": "BOX", "section_width_m": 0.1,
                             "section_depth_m": 0.1, "wall_thickness_m": 0.05})

    def test_boq_uses_profile_catalog_and_explicit_density(self):
        joints, members, assemblies, assignments = _sample()
        profiles = [
            {"profile_id": "P1", "section_shape": "PIPE", "outer_diameter_m": 1.0,
             "wall_thickness_m": 0.02, "material_grade": "S355", "density_kg_m3": 8000},
            {"profile_id": "P2", "section_shape": "BOX", "section_width_m": 0.4,
             "section_depth_m": 0.3, "wall_thickness_m": 0.02, "material_grade": "S355"},
        ]
        result = generate_preliminary_boq(joints, members, assemblies, assignments, profiles)
        expected = math.pi / 4 * (1.0**2 - 0.96**2) * 3 * 8000
        self.assertAlmostEqual(result["member_schedule"][0]["estimated_mass_kg"], expected, places=8)


    def test_automatic_suggestions_group_by_member_type_and_midpoint_elevation(self):
        joints, members, _, _ = _sample()
        members[1]["member_type"] = "LEG"
        result = suggest_assemblies_by_elevation_and_type(joints, members, elevation_bands=2)
        self.assertEqual(set(result["assignments"]), {"M1", "M2"})
        self.assertNotEqual(result["assignments"]["M1"], result["assignments"]["M2"])
        self.assertEqual(len(result["assemblies"]), 2)
        self.assertTrue(all(row["suggested"] for row in result["assemblies"]))
        self.assertEqual(result["status"], "REVIEW REQUIRED")

    def test_automatic_suggestions_reject_invalid_band_count_and_missing_node(self):
        joints, members, _, _ = _sample()
        with self.assertRaises(ValueError):
            suggest_assemblies_by_elevation_and_type(joints, members, elevation_bands=0)
        members[0]["start_joint"] = "MISSING"
        with self.assertRaisesRegex(ValueError, "unknown endpoint"):
            suggest_assemblies_by_elevation_and_type(joints, members)


    def test_three_view_svg_contains_member_labels_dimensions_and_review_notice(self):
        joints, members, _, _ = _sample()
        svg = generate_subassembly_arrangement_svg(
            joints, members, "A-LEG", {"M1": "A-LEG", "M2": "A-BAY"},
            project_name="Test Jacket", drawing_number="JKT-SUB-001", revision="B",
        )
        root = ET.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn("<svg", svg)
        self.assertIn("FRONT ELEVATION", svg)
        self.assertIn("SIDE ELEVATION", svg)
        self.assertIn("PLAN", svg)
        self.assertIn("M1", svg)
        self.assertIn("OVERALL 3.000 m", svg)
        self.assertIn("MEMBER / MATERIAL SCHEDULE", svg)
        self.assertIn("CL LENGTH (m)", svg)
        self.assertIn("NOT FOR FABRICATION", svg)
        self.assertIn("JKT-SUB-001", svg)

    def test_three_view_svg_rejects_empty_or_invalid_assembly(self):
        joints, members, _, _ = _sample()
        with self.assertRaisesRegex(ValueError, "contains no assigned members"):
            generate_subassembly_arrangement_svg(joints, members, "EMPTY", {})
        members[0]["end_joint"] = "UNKNOWN"
        with self.assertRaisesRegex(ValueError, "unknown endpoint"):
            generate_subassembly_arrangement_svg(joints, members, "A-LEG", {"M1": "A-LEG"})


    def test_jacket_rules_group_leg_and_face_and_flag_boundary_crossing_diagonals(self):
        joints = [
            {"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
            {"joint_id": "B", "x_m": 0, "y_m": 0, "z_m": 10},
            {"joint_id": "C", "x_m": 10, "y_m": 0, "z_m": 5},
            {"joint_id": "D", "x_m": 10, "y_m": 10, "z_m": 10},
            {"joint_id": "E", "x_m": 10, "y_m": 0, "z_m": 0},
        ]
        members = [
            {"member_id": "LEG-1", "member_type": "LEG", "start_joint": "A", "end_joint": "B"},
            {"member_id": "BRACE-1", "member_type": "BRACE", "start_joint": "A", "end_joint": "C"},
            {"member_id": "DIAG-X", "member_type": "BRACE", "start_joint": "A", "end_joint": "D"},
        ]
        result = suggest_jacket_assemblies(joints, members, elevation_bands=2)
        by_id = {row["member_id"]: row for row in result["member_classification"]}
        self.assertEqual(by_id["LEG-1"]["category"], "LEG")
        self.assertEqual(by_id["LEG-1"]["zone"], "LEG-XMIN-YMIN")
        self.assertEqual(by_id["BRACE-1"]["category"], "FACE")
        self.assertEqual(by_id["BRACE-1"]["zone"], "YMIN")
        self.assertEqual(by_id["DIAG-X"]["category"], "AMBIGUOUS")
        self.assertEqual(result["ambiguous_face_member_ids"], ["DIAG-X"])
        self.assertEqual(set(result["crosses_elevation_band"]), {"LEG-1", "BRACE-1", "DIAG-X"})
        self.assertEqual(set(result["assignments"]), {"LEG-1", "BRACE-1", "DIAG-X"})
        self.assertEqual(len(result["assignments"]), len(set(result["assignments"])))
        self.assertEqual(result["status"], "REVIEW REQUIRED")

    def test_jacket_rules_reject_invalid_plan_and_coordinate_tolerance(self):
        joints = [
            {"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
            {"joint_id": "B", "x_m": 0, "y_m": 0, "z_m": 5},
        ]
        with self.assertRaisesRegex(ValueError, "plan extents"):
            suggest_jacket_assemblies(joints, [], elevation_bands=2)
        joints[1]["x_m"] = 10
        with self.assertRaisesRegex(ValueError, "tolerance"):
            suggest_jacket_assemblies(joints, [], coordinate_tolerance_m=0)

    def test_xlsx_export_has_four_required_sheets_and_explicit_basis(self):
        from io import BytesIO
        from openpyxl import load_workbook
        from engineering_validation.geometry.fabrication_boq_xlsx import build_preliminary_boq_xlsx
        joints, members, assemblies, assignments = _sample()
        result = generate_preliminary_boq(joints, members, assemblies, assignments)
        payload = build_preliminary_boq_xlsx(
            result, source_model_signature="abc123", project_name="Test Jacket",
            drawing_number="FAB-TEST-001", revision="B",
        )
        workbook = load_workbook(BytesIO(payload), data_only=True)
        self.assertEqual(workbook.sheetnames, [
            "Assembly Register", "Member Schedule", "Material BOQ", "Calculation Basis"
        ])
        basis = {row[0]: row[1] for row in workbook["Calculation Basis"].iter_rows(min_row=2, values_only=True)}
        self.assertEqual(basis["Source model SHA-256"], "abc123")
        self.assertIn("NOT fabrication cut length", basis["Length basis"])
        self.assertIn("bevel", basis["Excluded quantities"])
        self.assertEqual(basis["Status"], "REVIEW REQUIRED")

    def test_assignment_edit_invalidates_cached_boq_and_source_signature(self):
        from engineering_validation.geometry.fabrication_boq_state import invalidate_fabrication_boq

        state = {
            "fabrication_boq_result": {"totals": {"member_count": 2}},
            "fabrication_boq_source_signature": "a" * 64,
        }
        invalidate_fabrication_boq(state)
        self.assertIsNone(state["fabrication_boq_result"])
        self.assertIsNone(state["fabrication_boq_source_signature"])

    def test_canonical_model_change_invalidates_boq_and_old_signature(self):
        from engineering_validation.geometry.fabrication_boq_state import (
            canonical_fabrication_model_signature,
            invalidate_stale_fabrication_boq,
        )

        joints, members, _, _ = _sample()
        profiles = []
        original_signature = canonical_fabrication_model_signature(joints, members, profiles)
        state = {
            "fabrication_boq_result": {
                "totals": {"member_count": 2},
                "source_model_signature": original_signature,
            },
            "fabrication_boq_source_signature": original_signature,
        }
        changed_joints = [dict(row) for row in joints]
        changed_joints[1]["z_m"] = float(changed_joints[1]["z_m"]) + 0.25
        changed_signature = canonical_fabrication_model_signature(changed_joints, members, profiles)

        self.assertNotEqual(original_signature, changed_signature)
        self.assertTrue(invalidate_stale_fabrication_boq(state, changed_signature))
        self.assertIsNone(state["fabrication_boq_result"])
        self.assertIsNone(state["fabrication_boq_source_signature"])
        self.assertTrue(state["fabrication_stale_model_notice"])

    def test_unchanged_canonical_model_keeps_cached_boq(self):
        from engineering_validation.geometry.fabrication_boq_state import (
            canonical_fabrication_model_signature,
            invalidate_stale_fabrication_boq,
        )

        joints, members, _, _ = _sample()
        signature = canonical_fabrication_model_signature(joints, members, [])
        cached = {"totals": {"member_count": 2}}
        state = {
            "fabrication_boq_result": cached,
            "fabrication_boq_source_signature": signature,
        }
        self.assertFalse(invalidate_stale_fabrication_boq(state, signature))
        self.assertIs(state["fabrication_boq_result"], cached)
        self.assertEqual(state["fabrication_boq_source_signature"], signature)

if __name__ == "__main__":
    unittest.main()
