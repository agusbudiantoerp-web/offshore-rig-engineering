import unittest

from engineering_validation.benchmarks.fixed_leg_reference_geometry import (
    build_four_leg_jacket_reference,
)


class FixedLegReferenceGeometryTests(unittest.TestCase):
    def test_default_reference_geometry_is_symmetric_and_connected(self):
        model = build_four_leg_jacket_reference()
        model.validate()
        self.assertEqual(len(model.nodes), 16)
        self.assertEqual(len([m for m in model.members if m.kind == "LEG"]), 12)
        self.assertEqual(len([m for m in model.members if m.kind == "HORIZONTAL"]), 16)
        self.assertEqual(len([m for m in model.members if m.kind == "DIAGONAL"]), 24)
        self.assertEqual(model.bay_elevations_m[0], -61.0)
        self.assertEqual(model.bay_elevations_m[-1], 0.0)

    def test_custom_water_depth_and_bay_count(self):
        model = build_four_leg_jacket_reference(
            water_depth_m=45.0, leg_spacing_m=24.0, bay_count=2)
        self.assertEqual(len(model.nodes), 12)
        self.assertEqual(model.bay_elevations_m, (-45.0, -22.5, 0.0))

    def test_invalid_geometry_is_rejected(self):
        with self.assertRaises(ValueError):
            build_four_leg_jacket_reference(water_depth_m=0)
        with self.assertRaises(ValueError):
            build_four_leg_jacket_reference(bay_count=0)


if __name__ == "__main__":
    unittest.main()
