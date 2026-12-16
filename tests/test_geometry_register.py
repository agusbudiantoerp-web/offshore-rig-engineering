import ast
from pathlib import Path
import unittest

from engineering_validation.geometry.geometry_register import validate_geometry


ROOT = Path(__file__).parents[1]
PAGE = ROOT / "ocean_intella" / "quacking_dolphin" / "pages" / "4_Geometry_Builder.py"
HOME = ROOT / "ocean_intella" / "quacking_dolphin" / "app.py"


class GeometryRegisterValidationTests(unittest.TestCase):
    def setUp(self):
        self.joints = [
            {"joint_id": "J1", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "J2", "x_m": 0.0, "y_m": 0.0, "z_m": 10.0},
        ]
        self.members = [{
            "member_id": "M1", "start_joint": "J1", "end_joint": "J2",
            "outer_diameter_m": 1.0, "wall_thickness_m": 0.05,
        }]

    def test_valid_member_derives_length_area_and_volume(self):
        result = validate_geometry(self.joints, self.members)
        self.assertTrue(result["valid"], result["issues"])
        self.assertAlmostEqual(result["derived_members"][0]["length_m"], 10.0)
        self.assertAlmostEqual(result["derived_members"][0]["steel_area_m2"], 3.141592653589793 * 0.0475)
        self.assertAlmostEqual(result["derived_members"][0]["geometric_steel_volume_m3"], 10.0 * 3.141592653589793 * 0.0475)

    def test_duplicate_ids_are_rejected(self):
        joints = self.joints + [dict(self.joints[0])]
        result = validate_geometry(joints, self.members)
        self.assertFalse(result["valid"])
        self.assertTrue(any("Duplicate joint IDs" in issue for issue in result["issues"]))

    def test_missing_connectivity_and_orphan_joint_are_reported(self):
        members = [dict(self.members[0], end_joint="J9")]
        result = validate_geometry(self.joints, members)
        self.assertFalse(result["valid"])
        self.assertTrue(any("missing start/end joint" in issue for issue in result["issues"]))
        self.assertTrue(any("Unconnected joints" in issue for issue in result["issues"]))

    def test_invalid_tubular_dimensions_are_rejected(self):
        for diameter, wall in ((1.0, 0.0), (1.0, 0.5), (-1.0, 0.1), (float("nan"), 0.1)):
            with self.subTest(diameter=diameter, wall=wall):
                result = validate_geometry(self.joints, [dict(
                    self.members[0], outer_diameter_m=diameter, wall_thickness_m=wall
                )])
                self.assertFalse(result["valid"])
                self.assertTrue(any("invalid tubular" in issue for issue in result["issues"]))

    def test_distinct_joint_ids_at_coincident_coordinates_are_rejected(self):
        joints = self.joints + [
            {"joint_id": "J3", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0}
        ]
        members = [
            self.members[0],
            {"member_id": "M2", "start_joint": "J2", "end_joint": "J3",
             "outer_diameter_m": 1.0, "wall_thickness_m": 0.05},
        ]
        result = validate_geometry(joints, members)
        self.assertFalse(result["valid"])
        self.assertTrue(any("coincident with joint" in issue for issue in result["issues"]))

    def test_nonfinite_coordinates_and_zero_length_are_rejected(self):
        bad = [dict(self.joints[0], x_m=float("inf")), self.joints[1]]
        result = validate_geometry(bad, self.members)
        self.assertFalse(result["valid"])
        self.assertTrue(any("invalid finite" in issue for issue in result["issues"]))
        coincident = [self.joints[0], dict(self.joints[1], x_m=0, y_m=0, z_m=0)]
        result = validate_geometry(coincident, self.members)
        self.assertFalse(result["valid"])
        self.assertTrue(any("zero or invalid length" in issue for issue in result["issues"]))

    def test_empty_register_is_not_valid(self):
        result = validate_geometry([], [])
        self.assertFalse(result["valid"])


class GeometryBuilderPageTests(unittest.TestCase):
    def test_page_and_home_parse_and_navigation_exists(self):
        ast.parse(PAGE.read_text(encoding="utf-8"))
        home = HOME.read_text(encoding="utf-8")
        ast.parse(home)
        self.assertIn("pages/4_Geometry_Builder.py", home)

    def test_ui_discloses_screening_only_and_supports_json_export(self):
        source = PAGE.read_text(encoding="utf-8")
        self.assertIn("st.data_editor(", source)
        self.assertIn("st.download_button(", source)
        self.assertIn("NO STRUCTURAL SOLVER", source)
        self.assertIn("NOT DESIGN APPROVAL", source)


if __name__ == "__main__":
    unittest.main()
