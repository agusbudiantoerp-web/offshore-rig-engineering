import ast
import unittest
from pathlib import Path

from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog,
    validate_member_assignments, validate_profile_catalog, update_member_assignment,
)


class MemberAssignmentTests(unittest.TestCase):
    def test_builder_page_syntax_and_stage2_controls(self):
        root = Path(__file__).parents[1]
        page = root / "ocean_intella" / "quacking_dolphin" / "pages" / "0_Main_Structure_Model_Builder.py"
        source = page.read_text(encoding="utf-8")
        ast.parse(source)
        for field in ("profile_id", "section_roll_deg", "local_y_reference",
                      "start_connection_type", "end_connection_type",
                      "start_bolt_diameter_mm", "start_weld_leg_mm"):
            self.assertIn(field, source)
        self.assertIn("main_structure_editor_revision", source)
        self.assertIn("main_structure_member_assignment_editor_{st.session_state['main_structure_editor_revision']}", source)
        self.assertIn("_bump_main_structure_editor_revision()", source)

    def setUp(self):
        self.members = [
            {"member_id": "LEG_1", "start_joint": "N1", "end_joint": "N2",
             "section_shape": "PIPE", "outer_diameter_m": 1.2, "wall_thickness_m": 0.04,
             "material": "S355"},
            {"member_id": "BRACE_1", "start_joint": "N2", "end_joint": "N3",
             "section_shape": "PIPE", "outer_diameter_m": 0.8, "wall_thickness_m": 0.03,
             "material": "S275"},
        ]

    def test_profile_catalog_has_pipe_and_box(self):
        profiles = default_profile_catalog()
        self.assertTrue(validate_profile_catalog(profiles)["valid"])

    def test_assign_different_profiles_material_and_connections(self):
        profiles = default_profile_catalog()
        assignments = [
            {**self.members[0], "profile_id": "CHS_1200x40", "material_grade": "S355",
             "section_roll_deg": 15, "start_connection_type": "BOLTED",
             "start_connection_id": "CONN_N1", "end_connection_id": "CONN_N2",
             "start_bolt_count": 4, "start_bolt_diameter_mm": 20, "end_weld_leg_mm": 8},
            {**self.members[1], "profile_id": "RHS_600x400x25", "material_grade": "S275",
             "section_roll_deg": 45, "end_connection_type": "WELDED",
             "start_connection_id": "CONN_N2", "end_connection_id": "CONN_N3",
             "start_weld_leg_mm": 8, "end_weld_leg_mm": 8},
        ]
        result = validate_member_assignments(assignments, profiles)
        self.assertTrue(result["valid"], result["issues"])
        enriched = apply_member_assignments(assignments, profiles)
        self.assertEqual(enriched[0]["section_shape"], "PIPE")
        self.assertEqual(enriched[1]["section_shape"], "BOX")
        self.assertEqual(enriched[0]["material_properties"]["fy_mpa"], MATERIALS["S355"]["fy_mpa"])
        self.assertEqual(enriched[1]["material_properties"]["fy_mpa"], MATERIALS["S275"]["fy_mpa"])
        self.assertEqual(enriched[0]["start_connection_type"], "BOLTED")

    def test_invalid_profile_and_connection_rejected(self):
        profiles = default_profile_catalog()
        bad = [{**self.members[0], "profile_id": "UNKNOWN", "start_connection_type": "MAGIC",
                "start_connection_id": "CONN_N1", "end_connection_id": "CONN_N2"}]
        result = validate_member_assignments(bad, profiles)
        self.assertFalse(result["valid"])
        self.assertTrue(result["issues"])

    def test_user_defined_material_requires_and_carries_properties(self):
        profiles = default_profile_catalog()
        profiles[0].update({"material_grade": "Other / user-defined", "fy_mpa": 315.0,
            "fu_mpa": 450.0, "elastic_modulus_mpa": 195000.0, "density_kg_m3": 7800.0})
        member = [{**self.members[0], "profile_id": "CHS_1200x40",
            "material_grade": "Other / user-defined", "start_connection_id": "CONN_N1",
            "end_connection_id": "CONN_N2"}]
        result = validate_member_assignments(member, profiles)
        self.assertTrue(result["valid"], result["issues"])
        enriched = apply_member_assignments(member, profiles)
        self.assertEqual(enriched[0]["material_properties"]["fy_mpa"], 315.0)

    def test_bad_section_dimensions_rejected(self):
        profiles = default_profile_catalog()
        profiles[0]["wall_thickness_m"] = 1.0
        self.assertFalse(validate_profile_catalog(profiles)["valid"])

    def test_updating_one_member_assignment_does_not_mutate_other_members(self):
        original = [dict(row) for row in self.members]
        updated = update_member_assignment(self.members, "LEG_1", {
            "profile_id": "CHS_1200x40", "material_grade": "S355", "section_roll_deg": 30.0,
        })
        self.assertEqual(updated[0]["profile_id"], "CHS_1200x40")
        self.assertNotIn("profile_id", updated[1])
        self.assertEqual(updated[1], original[1])
        self.assertEqual(self.members, original)

    def test_nested_member_metadata_is_deep_copied_during_assignment_update(self):
        members = [
            {**self.members[0], "metadata": {"audit": {"revision": 1}}},
            {**self.members[1], "metadata": {"audit": {"revision": 7}}},
        ]
        updated = update_member_assignment(members, "LEG_1", {"section_roll_deg": 20.0})
        updated[0]["metadata"]["audit"]["revision"] = 99
        self.assertEqual(members[0]["metadata"]["audit"]["revision"], 1)
        self.assertEqual(updated[1]["metadata"]["audit"]["revision"], 7)
        self.assertEqual(members[1]["metadata"]["audit"]["revision"], 7)

    def test_assignment_enrichment_does_not_mutate_nested_source_records(self):
        profiles = default_profile_catalog()
        members = [{**self.members[0], "profile_id": "CHS_1200x40",
                    "metadata": {"source": {"tag": "original"}}}]
        enriched = apply_member_assignments(members, profiles)
        enriched[0]["metadata"]["source"]["tag"] = "changed"
        enriched[0]["material_properties"]["fy_mpa"] = 1.0
        self.assertEqual(members[0]["metadata"]["source"]["tag"], "original")
        self.assertNotIn("material_properties", members[0])

    def test_member_assignment_update_requires_exactly_one_member(self):
        with self.assertRaises(ValueError):
            update_member_assignment(self.members, "MISSING", {"section_roll_deg": 10.0})
        duplicated = self.members + [dict(self.members[0])]
        with self.assertRaises(ValueError):
            update_member_assignment(duplicated, "LEG_1", {"section_roll_deg": 10.0})


if __name__ == "__main__":
    unittest.main()
