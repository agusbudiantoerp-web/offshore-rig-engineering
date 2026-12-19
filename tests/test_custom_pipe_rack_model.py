import unittest

from engineering_validation.geometry.main_structure_model import build_custom_pipe_rack
from engineering_validation.geometry.geometry_register import validate_geometry


class CustomPipeRackBuilderTests(unittest.TestCase):
    def setUp(self):
        self.profile = {
            "section_shape": "PIPE",
            "outer_diameter_m": 0.4064,
            "wall_thickness_m": 0.0127,
            "material": "S355",
        }

    def test_custom_bays_tiers_and_bracing_generate_connected_model(self):
        joints, members = build_custom_pipe_rack(
            [6.0, 7.5], [3.0], [0.0, 4.5, 8.0], self.profile,
            add_longitudinal_bracing=True,
            add_transverse_bracing=True,
        )
        # 3 X grid lines × 2 Y grid lines × 3 elevations.
        self.assertEqual(len(joints), 18)
        self.assertEqual(len({row["joint_id"] for row in joints}), 18)
        self.assertTrue(any(row["member_type"] == "COLUMN" for row in members))
        self.assertTrue(any(row["member_type"] == "BEAM" for row in members))
        self.assertTrue(any(row["member_type"] == "BRACE" for row in members))
        report = validate_geometry(joints, members)
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual({row["z_m"] for row in joints}, {0.0, 4.5, 8.0})

    def test_bracing_can_be_disabled_independently(self):
        joints, members = build_custom_pipe_rack(
            [5.0], [2.5], [0.0, 3.0, 6.0], self.profile,
            add_longitudinal_bracing=False,
            add_transverse_bracing=False,
        )
        self.assertFalse(any(row["member_type"] == "BRACE" for row in members))
        self.assertEqual(len(joints), 12)

    def test_invalid_spacing_and_tier_elevations_are_rejected(self):
        invalid_cases = [
            ([], [3.0], [0.0, 4.0]),
            ([5.0], [0.0], [0.0, 4.0]),
            ([5.0], [3.0], [1.0, 4.0]),
            ([5.0], [3.0], [0.0, 4.0, 4.0]),
            ([5.0], [3.0], [0.0]),
        ]
        for x, y, z in invalid_cases:
            with self.subTest(x=x, y=y, z=z):
                with self.assertRaises(ValueError):
                    build_custom_pipe_rack(x, y, z, self.profile)

    def test_invalid_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            build_custom_pipe_rack([5.0], [3.0], [0.0, 4.0], {"section_shape": "PLATE"})


if __name__ == "__main__":
    unittest.main()
