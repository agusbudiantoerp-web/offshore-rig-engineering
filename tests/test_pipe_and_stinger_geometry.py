import math
import unittest

from engineering_validation.pipe_section import PipeSectionInputs, calculate_pipe_section
from engineering_validation.stinger_geometry import calculate_stinger_geometry


class PipeSectionTests(unittest.TestCase):
    def setUp(self):
        self.data = PipeSectionInputs(
            steel_od_mm=323.9, steel_wall_thickness_mm=14.2,
            steel_density_kg_m3=7850, fbe_thickness_mm=0.5,
            fbe_density_kg_m3=1300, concrete_thickness_mm=50,
            concrete_density_kg_m3=2250, seawater_density_kg_m3=1025,
        )

    def test_annular_geometry_and_mass_balance(self):
        result = calculate_pipe_section(self.data)
        self.assertGreater(result["steel_area_m2"], 0)
        self.assertGreater(result["concrete_area_m2"], 0)
        self.assertAlmostEqual(
            result["dry_mass_kg_per_m"],
            result["steel_mass_kg_per_m"] + result["fbe_mass_kg_per_m"] + result["concrete_mass_kg_per_m"],
        )
        self.assertAlmostEqual(
            result["submerged_mass_kg_per_m"],
            result["dry_mass_kg_per_m"] - result["displaced_water_mass_kg_per_m"],
        )

    def test_buoyancy_state_can_be_negative_or_positive(self):
        heavy = calculate_pipe_section(self.data)
        light = calculate_pipe_section(PipeSectionInputs(
            steel_od_mm=100, steel_wall_thickness_mm=1,
            steel_density_kg_m3=100, seawater_density_kg_m3=1025,
        ))
        self.assertEqual(heavy["buoyancy_state"], "NEGATIVELY_BUOYANT")
        self.assertEqual(light["buoyancy_state"], "BUOYANT")
        self.assertLess(light["submerged_weight_N_per_m"], 0)

    def test_rejects_impossible_pipe_wall(self):
        with self.assertRaises(ValueError):
            calculate_pipe_section(PipeSectionInputs(steel_od_mm=100, steel_wall_thickness_mm=50, steel_density_kg_m3=7850))

    def test_rejects_non_finite_input(self):
        with self.assertRaises(ValueError):
            calculate_pipe_section(PipeSectionInputs(steel_od_mm=math.nan, steel_wall_thickness_mm=5, steel_density_kg_m3=7850))


class StingerGeometryTests(unittest.TestCase):
    def test_semicircle_chord(self):
        result = calculate_stinger_geometry(10, 20)
        self.assertAlmostEqual(result["central_angle_deg"], 180.0)
        self.assertAlmostEqual(result["arc_length_m"], math.pi * 10)
        self.assertAlmostEqual(result["sagitta_m"], 10.0)

    def test_rejects_chord_longer_than_diameter(self):
        with self.assertRaises(ValueError):
            calculate_stinger_geometry(10, 20.01)


if __name__ == "__main__":
    unittest.main()
