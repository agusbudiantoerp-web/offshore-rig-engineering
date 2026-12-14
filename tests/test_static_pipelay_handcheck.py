import unittest

from engineering_validation.benchmarks.static_pipelay_weight_handcheck import (
    calculate_pipe_weight_handcheck,
)


class StaticPipelayWeightHandcheckTests(unittest.TestCase):
    def test_fractional_pipe_and_coating_reference_case(self):
        result = calculate_pipe_weight_handcheck(
            steel_od_mm=323.9,
            wall_thickness_mm=14.2,
            fbe_thickness_mm=0.5,
            concrete_thickness_mm=50.0,
            steel_density_kg_m3=7850.0,
            fbe_density_kg_m3=1300.0,
            concrete_density_kg_m3=2250.0,
            seawater_density_kg_m3=1025.0,
        )
        self.assertAlmostEqual(result.steel_area_mm2, 13808.9036, places=4)
        self.assertAlmostEqual(result.fbe_area_mm2, 509.3080, places=4)
        self.assertAlmostEqual(result.concrete_area_mm2, 58859.3, places=3)
        self.assertAlmostEqual(result.hydrodynamic_diameter_mm, 424.9, places=6)
        self.assertAlmostEqual(result.steel_mass_kg_per_m, 108.39989326, places=7)
        self.assertAlmostEqual(result.fbe_mass_kg_per_m, 0.6621004, places=7)
        self.assertAlmostEqual(result.concrete_mass_kg_per_m, 132.433425, places=6)
        self.assertAlmostEqual(result.displaced_water_mass_kg_per_m, 145.26700555, places=7)
        self.assertAlmostEqual(result.air_weight_N_per_m, 2369.07005705, places=6)
        self.assertAlmostEqual(result.submerged_weight_N_per_m, 944.00073265, places=6)

    def test_thin_wall_and_coatings_avoid_squared_diameter_cancellation(self):
        result = calculate_pipe_weight_handcheck(
            steel_od_mm=1000.0,
            wall_thickness_mm=1.0e-8,
            fbe_thickness_mm=1.0e-8,
            concrete_thickness_mm=1.0e-8,
            steel_density_kg_m3=7850.0,
            fbe_density_kg_m3=1300.0,
            concrete_density_kg_m3=2250.0,
            seawater_density_kg_m3=1025.0,
        )
        self.assertGreater(result.steel_area_mm2, 0.0)
        self.assertGreater(result.fbe_area_mm2, 0.0)
        self.assertGreater(result.concrete_area_mm2, 0.0)
        # Factored annulus identities retain positive areas; allow a few ulps
        # of floating-point rounding at this very small absolute scale.
        self.assertAlmostEqual(result.steel_area_mm2, 3.14e-5, places=14)
        self.assertAlmostEqual(result.fbe_area_mm2, 3.14e-5, places=14)
        self.assertAlmostEqual(result.concrete_area_mm2, 3.14e-5, places=14)

    def test_invalid_geometry_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "geometry is invalid"):
            calculate_pipe_weight_handcheck(
                steel_od_mm=323.9, wall_thickness_mm=200,
                fbe_thickness_mm=0, concrete_thickness_mm=0,
                steel_density_kg_m3=7850, fbe_density_kg_m3=1300,
                concrete_density_kg_m3=2250, seawater_density_kg_m3=1025,
            )

    def test_integer_too_large_for_float_is_rejected_cleanly(self):
        with self.assertRaisesRegex(ValueError, "representable numbers"):
            calculate_pipe_weight_handcheck(
                steel_od_mm=10**1000, wall_thickness_mm=1,
                fbe_thickness_mm=0, concrete_thickness_mm=0,
                steel_density_kg_m3=7850, fbe_density_kg_m3=1300,
                concrete_density_kg_m3=2250, seawater_density_kg_m3=1025,
            )

    def test_finite_inputs_with_overflowing_derived_area_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "numeric range"):
            calculate_pipe_weight_handcheck(
                steel_od_mm=1.0e200, wall_thickness_mm=1.0e199,
                fbe_thickness_mm=0, concrete_thickness_mm=0,
                steel_density_kg_m3=7850, fbe_density_kg_m3=1300,
                concrete_density_kg_m3=2250, seawater_density_kg_m3=1025,
            )

    def test_finite_inputs_with_overflowing_derived_mass_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "numeric range"):
            calculate_pipe_weight_handcheck(
                steel_od_mm=1.0e5, wall_thickness_mm=1.0e4,
                fbe_thickness_mm=0, concrete_thickness_mm=0,
                steel_density_kg_m3=1.0e308, fbe_density_kg_m3=1300,
                concrete_density_kg_m3=2250, seawater_density_kg_m3=1025,
            )


if __name__ == "__main__":
    unittest.main()
