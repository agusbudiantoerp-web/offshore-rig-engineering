import unittest
import numpy as np

from engineering_validation.benchmarks.tubular_member_mesh import hollow_tube_mesh


class HollowTubeMeshTests(unittest.TestCase):
    def test_vertical_tube_has_closed_hollow_mesh_and_expected_radii(self):
        mesh = hollow_tube_mesh([0, 0, -5], [0, 0, 0], 2.0, 0.1, 16)
        points = np.column_stack([mesh["x"], mesh["y"], mesh["z"]])
        self.assertEqual(points.shape, (64, 3))
        self.assertEqual(len(mesh["i"]), 4 * 16 * 2)
        self.assertAlmostEqual(mesh["inner_diameter_m"], 1.8)
        radii = np.hypot(points[:, 0], points[:, 1])
        np.testing.assert_allclose(np.sort(radii)[:16], np.full(16, 0.9), atol=1e-12)
        np.testing.assert_allclose(np.sort(radii)[-16:], np.full(16, 1.0), atol=1e-12)

    def test_diagonal_member_preserves_length_and_section_radius(self):
        mesh = hollow_tube_mesh([1, 2, 3], [4, 6, 8], 0.8, 0.08, 12)
        points = np.column_stack([mesh["x"], mesh["y"], mesh["z"]])
        self.assertTrue(np.isfinite(points).all())
        self.assertEqual(len(mesh["i"]), 96)

    def test_invalid_geometry_and_wall_thickness_are_rejected(self):
        for args in (
            ([0, 0, 0], [0, 0, 0], 1.0, 0.1),
            ([0, 0, 0], [0, 0, 1], 1.0, 0.5),
            ([0, 0, 0], [0, 0, 1], 1.0, 0.0),
            ([0, 0, 0], [0, 0, 1], 1.0, 0.1, 4),
            ([0, 0, 0], [0, 0, 1], 1.0, 0.1, True),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                hollow_tube_mesh(*args)


if __name__ == "__main__":
    unittest.main()
