import math
import unittest

import numpy as np

from engineering_validation.geometry.member_section_display import member_section_mesh


class MemberSectionDisplayTests(unittest.TestCase):
    def test_pipe_mesh_uses_outer_diameter_and_wall_thickness(self):
        member = {"section_shape": "PIPE", "outer_diameter_m": 1.2,
                  "wall_thickness_m": 0.04, "local_y_reference": "GLOBAL_Z"}
        mesh = member_section_mesh(member, [0, 0, 0], [0, 0, 5], segments=20)
        self.assertEqual(len(mesh["x"]), 80)
        self.assertEqual(len(mesh["i"]), 160)
        radii = np.hypot(mesh["x"][:20], mesh["y"][:20])
        self.assertTrue(np.allclose(radii, 0.6))
        inner = np.hypot(mesh["x"][40:60], mesh["y"][40:60])
        self.assertTrue(np.allclose(inner, 0.56))
        self.assertAlmostEqual(mesh["length_m"], 5.0)

    def test_box_mesh_uses_width_depth_and_wall_thickness(self):
        member = {"section_shape": "BOX", "section_width_m": 0.8,
                  "section_depth_m": 0.5, "wall_thickness_m": 0.025,
                  "local_y_reference": "GLOBAL_Z"}
        mesh = member_section_mesh(member, [0, 0, 0], [3, 0, 4])
        self.assertEqual(len(mesh["x"]), 16)
        self.assertEqual(len(mesh["i"]), 32)
        points = np.asarray(list(zip(mesh["x"], mesh["y"], mesh["z"])))
        self.assertTrue(np.isfinite(points).all())
        self.assertAlmostEqual(mesh["length_m"], 5.0)
        self.assertAlmostEqual(max(mesh["x"]) - min(mesh["x"]), 3.0 + 0.8, places=6)

    def test_invalid_or_zero_length_member_is_rejected(self):
        pipe = {"section_shape": "PIPE", "outer_diameter_m": 0.1,
                "wall_thickness_m": 0.05}
        with self.assertRaises(ValueError):
            member_section_mesh(pipe, [0, 0, 0], [0, 0, 0])
        with self.assertRaises(ValueError):
            member_section_mesh(pipe, [0, 0, 0], [0, 0, 1])


if __file__ == "__main__":
    unittest.main()
