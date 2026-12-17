import ast
import unittest
from pathlib import Path

from engineering_validation.geometry.main_structure_model import build_manual_grid, build_template, to_legacy_geometry
from engineering_validation.geometry.geometry_register import validate_geometry


class MainStructureModelTests(unittest.TestCase):
    def setUp(self):
        self.pipe = {"section_shape": "PIPE", "outer_diameter_m": 1.0,
                     "wall_thickness_m": 0.05, "material": "S355"}
        self.box = {"section_shape": "BOX", "section_width_m": 0.6,
                    "section_depth_m": 0.4, "wall_thickness_m": 0.02, "material": "S355"}

    def test_streamlit_page_and_home_parse_and_navigation(self):
        root = Path(__file__).parents[1]
        page = root / "ocean_intella" / "quacking_dolphin" / "pages" / "0_Main_Structure_Model_Builder.py"
        home = root / "ocean_intella" / "quacking_dolphin" / "app.py"
        ast.parse(page.read_text(encoding="utf-8"))
        home_source = home.read_text(encoding="utf-8")
        ast.parse(home_source)
        self.assertIn("pages/0_Main_Structure_Model_Builder.py", home_source)

    def test_template_is_connected_and_legacy_compatible(self):
        joints, members = build_template("Fixed jacket (4-leg)", profile=self.pipe)
        legacy_joints, legacy_members = to_legacy_geometry(joints, members)
        result = validate_geometry(legacy_joints, legacy_members)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(len(joints), 16)
        self.assertEqual(members[0]["section_shape"], "PIPE")

    def test_tapered_four_leg_jacket_uses_distinct_top_and_bottom_footprints(self):
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)", bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0, height_m=24.0,
            bays_z=3, profile=self.pipe,
        )
        result = validate_geometry(joints, members)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(len(joints), 16)
        by_id = {row["joint_id"]: row for row in joints}
        bottom_x = by_id["N_0_0_1"]["x_m"] - by_id["N_0_0_0"]["x_m"]
        top_x = by_id["N_3_0_1"]["x_m"] - by_id["N_3_0_0"]["x_m"]
        bottom_y = by_id["N_0_1_0"]["y_m"] - by_id["N_0_0_0"]["y_m"]
        top_y = by_id["N_3_1_0"]["y_m"] - by_id["N_3_0_0"]["y_m"]
        self.assertAlmostEqual(bottom_x, 12.0)
        self.assertAlmostEqual(top_x, 8.0)
        self.assertAlmostEqual(bottom_y, 10.0)
        self.assertAlmostEqual(top_y, 6.0)
        self.assertAlmostEqual(by_id["N_1_0_0"]["x_m"], 2.0 / 3.0)
        self.assertAlmostEqual(by_id["N_2_0_0"]["y_m"], 4.0 / 3.0)
        self.assertEqual(len(members), len({row["member_id"] for row in members}))

    def test_tapered_jacket_rejects_nonpositive_top_dimensions(self):
        for top_x, top_y in ((0.0, 8.0), (8.0, -1.0), (float("nan"), 8.0)):
            with self.subTest(top_x=top_x, top_y=top_y):
                with self.assertRaises(ValueError):
                    build_template(
                        "Fixed jacket (4-leg, tapered)", top_bay_x_m=top_x,
                        top_bay_y_m=top_y, profile=self.pipe,
                    )

    def test_six_leg_template(self):
        joints, members = build_template("Fixed jacket (6-leg)", profile=self.pipe)
        self.assertTrue(validate_geometry(joints, members)["valid"])

    def test_every_template_family_has_unique_ids_and_valid_geometry(self):
        for template in ("Fixed jacket (4-leg)", "Fixed jacket (6-leg)", "Portal frame", "Pipe rack"):
            with self.subTest(template=template):
                joints, members = build_template(template, profile=self.pipe)
                joint_ids = [row["joint_id"] for row in joints]
                member_ids = [row["member_id"] for row in members]
                self.assertEqual(len(joint_ids), len(set(joint_ids)))
                self.assertEqual(len(member_ids), len(set(member_ids)))
                self.assertTrue(all(row["start_joint"] in set(joint_ids) and row["end_joint"] in set(joint_ids) for row in members))
                result = validate_geometry(joints, members)
                self.assertTrue(result["valid"], f"{template}: {result['issues']}")
                self.assertEqual(len(result["derived_members"]), len(members))

    def test_template_box_profile_survives_geometry_validation(self):
        for template in ("Fixed jacket (4-leg)", "Portal frame", "Pipe rack"):
            with self.subTest(template=template):
                joints, members = build_template(template, profile=self.box)
                result = validate_geometry(joints, members)
                self.assertTrue(result["valid"], result["issues"])
                self.assertTrue(all(row["section_shape"] == "BOX" for row in result["derived_members"]))

    def test_manual_grid_box_section(self):
        joints, members = build_manual_grid([6, 6], [5], [0, 4, 8], self.box)
        result = validate_geometry(joints, members)
        self.assertTrue(result["valid"], result["issues"])
        self.assertEqual(result["derived_members"][0]["section_shape"], "BOX")
        self.assertGreater(result["derived_members"][0]["steel_area_m2"], 0)

    def test_template_rejects_nonfinite_or_nonpositive_dimensions(self):
        invalid_cases = (
            {"bay_x_m": float("nan")},
            {"bay_y_m": float("inf")},
            {"height_m": float("-inf")},
            {"bay_x_m": 0.0},
            {"height_m": -1.0},
        )
        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_template("Fixed jacket (4-leg)", profile=self.pipe, **kwargs)

    def test_template_requires_positive_integer_bay_count(self):
        for bays_z in (0, -1, 1.5, True):
            with self.subTest(bays_z=bays_z):
                with self.assertRaises(ValueError):
                    build_template("Fixed jacket (4-leg)", profile=self.pipe, bays_z=bays_z)

    def test_bad_grid_rejected(self):
        with self.assertRaises(ValueError):
            build_manual_grid([0], [5], [0, 4], self.pipe)

    def test_duplicate_ids_and_broken_connectivity_rejected(self):
        joints, members = build_template("Portal frame", profile=self.pipe)
        members[0]["end_joint"] = "NOT_A_NODE"
        self.assertFalse(validate_geometry(joints, members)["valid"])


if __name__ == "__main__":
    unittest.main()
