import math
import unittest

from engineering_validation.pde_pipe_mass_properties import (
    compare_inherited_mass_parameter,
    compare_inherited_rotary_inertia,
    decompose_pipe_mass_properties,
)


class PdePipeMassPropertiesTests(unittest.TestCase):
    def base(self, **overrides):
        args = {
            "outer_diameter_m": 0.762,
            "inner_diameter_m": 0.696,
            "steel_density_kg_m3": 7850.0,
            "water_density_kg_m3": 1025.0,
        }
        args.update(overrides)
        return decompose_pipe_mass_properties(**args)

    def test_bare_empty_pipe_separates_physical_mass_buoyancy_and_added_mass(self):
        r = self.base()
        self.assertAlmostEqual(r["steel_mass_kg_m"], 593.2817615691663)
        self.assertEqual(r["structural_mass_kg_m"], r["steel_mass_kg_m"])
        self.assertEqual(r["total_physical_mass_kg_m"], r["steel_mass_kg_m"])
        self.assertAlmostEqual(r["displaced_water_mass_kg_m"], 467.4376494674417)
        self.assertAlmostEqual(r["net_submerged_mass_kg_m"], r["steel_mass_kg_m"] - r["displaced_water_mass_kg_m"])
        self.assertEqual(r["added_mass_axial_kg_m"], 0.0)
        self.assertEqual(r["added_mass_transverse_kg_m"], 0.0)
        self.assertEqual(r["added_mass_is_separate"], "true")

    def test_coating_contents_and_growth_are_independent_mass_layers(self):
        r = self.base(
            coating_thickness_m=0.01, coating_density_kg_m3=2250.0,
            contents_density_kg_m3=850.0, contents_fill_fraction=1.0,
            marine_growth_thickness_m=0.005, marine_growth_density_kg_m3=1300.0,
        )
        self.assertGreater(r["coating_mass_kg_m"], 0.0)
        self.assertGreater(r["contents_mass_kg_m"], 0.0)
        self.assertGreater(r["marine_growth_mass_kg_m"], 0.0)
        self.assertAlmostEqual(
            r["total_physical_mass_kg_m"],
            r["structural_mass_kg_m"] + r["coating_mass_kg_m"] + r["contents_mass_kg_m"] + r["marine_growth_mass_kg_m"],
        )

    def test_added_mass_is_explicit_and_not_in_physical_mass(self):
        base = self.base()
        added = self.base(added_mass_coefficient_axial=0.2, added_mass_coefficient_transverse=1.0)
        self.assertEqual(base["total_physical_mass_kg_m"], added["total_physical_mass_kg_m"])
        self.assertGreater(added["added_mass_axial_kg_m"], 0.0)
        self.assertGreater(added["added_mass_transverse_kg_m"], added["added_mass_axial_kg_m"])

    def test_concentric_inertia_is_positive_and_transverse_below_polar(self):
        r = self.base()
        self.assertGreater(r["polar_mass_moment_kg_m"], 0.0)
        self.assertGreater(r["diametral_mass_moment_kg_m"], 0.0)
        self.assertLess(r["diametral_mass_moment_kg_m"], r["polar_mass_moment_kg_m"])

    def test_empty_pipe_has_no_contents_mass(self):
        self.assertEqual(self.base()["contents_mass_kg_m"], 0.0)

    def test_partial_contents_fill_is_rejected(self):
        with self.assertRaises(ValueError):
            self.base(contents_density_kg_m3=850.0, contents_fill_fraction=0.5)

    def test_layer_density_required_for_nonzero_thickness(self):
        with self.assertRaises(ValueError):
            self.base(coating_thickness_m=0.01)

    def test_invalid_geometry_and_negative_coefficients_are_rejected(self):
        with self.assertRaises(ValueError):
            self.base(inner_diameter_m=0.8)
        with self.assertRaises(ValueError):
            self.base(added_mass_coefficient_transverse=-0.1)

    def test_nonfinite_inputs_and_derived_overflow_are_rejected(self):
        with self.assertRaises(ValueError):
            self.base(water_density_kg_m3=math.inf)
        with self.assertRaises(ValueError):
            self.base(outer_diameter_m=1e200, inner_diameter_m=1e199)


    def test_inherited_mp_matches_net_submerged_mass_not_bare_steel_mass(self):
        props = self.base()
        audit = compare_inherited_mass_parameter(125.90, props, relative_tolerance=0.01)
        self.assertTrue(audit["matches_net_submerged_mass"])
        self.assertFalse(audit["matches_structural_mass"])
        self.assertAlmostEqual(audit["net_submerged_mass_relative_error"], 0.00044410419639052214)
        self.assertEqual(
            audit["interpretation"],
            "numerically_matches_net_submerged_mass_not_structural_mass",
        )
        self.assertTrue(audit["potential_net_mass_used_as_inertia_warning"])
        self.assertAlmostEqual(props["structural_mass_kg_m"], 593.2817615691663)
        self.assertGreater(props["structural_mass_kg_m"] / 125.90, 4.7)
        self.assertEqual(audit["status"], "REVIEW_REQUIRED")

    def test_inherited_rotary_moments_are_compared_with_layer_resolved_moments(self):
        """Guard the homogeneous-annulus formula against layer-resolved mass moments."""
        props = self.base()
        audit = compare_inherited_rotary_inertia(125.90, props)
        self.assertAlmostEqual(
            audit["polar_relative_error"],
            1.0 - 125.90 / props["structural_mass_kg_m"],
        )
        self.assertAlmostEqual(
            audit["diametral_relative_error"],
            1.0 - 125.90 / props["structural_mass_kg_m"],
        )
        self.assertEqual(audit["status"], "REVIEW_REQUIRED")

    def test_layered_rotary_moments_include_each_concentric_material_layer(self):
        props = self.base(
            coating_thickness_m=0.01, coating_density_kg_m3=2250.0,
            contents_density_kg_m3=850.0, contents_fill_fraction=1.0,
            marine_growth_thickness_m=0.005, marine_growth_density_kg_m3=1300.0,
        )
        audit = compare_inherited_rotary_inertia(125.90, props)
        self.assertGreater(props["polar_mass_moment_kg_m"], 0.0)
        self.assertGreater(props["diametral_mass_moment_kg_m"], 0.0)
        self.assertGreater(audit["polar_relative_error"], 0.0)
        self.assertGreater(audit["diametral_relative_error"], 0.0)

    def test_rotary_comparison_rejects_invalid_mass_or_geometry(self):
        props = self.base()
        with self.assertRaises(ValueError):
            compare_inherited_rotary_inertia(math.nan, props)
        with self.assertRaises(ValueError):
            compare_inherited_rotary_inertia(125.90, {**props, "outer_diameter_m": 0.5})

    def test_inherited_mass_comparison_rejects_invalid_tolerance(self):
        props = self.base()
        with self.assertRaises(ValueError):
            compare_inherited_mass_parameter(125.90, props, relative_tolerance=1.0)
        with self.assertRaises(ValueError):
            compare_inherited_mass_parameter(math.nan, props)

    def test_inherited_mass_comparison_rejects_relative_error_overflow(self):
        tiny_candidates = {
            "structural_mass_kg_m": 1e-308,
            "total_physical_mass_kg_m": 1e-308,
            "net_submerged_mass_kg_m": 1e-308,
        }
        with self.assertRaises(ValueError):
            compare_inherited_mass_parameter(1e308, tiny_candidates)

    def test_gravity_weight_is_not_used_as_inertial_mass(self):
        r1 = self.base(gravity_m_s2=9.81)
        r2 = self.base(gravity_m_s2=1.0)
        self.assertEqual(r1["total_physical_mass_kg_m"], r2["total_physical_mass_kg_m"])
        self.assertNotEqual(r1["net_submerged_weight_n_m"], r2["net_submerged_weight_n_m"])


if __name__ == "__main__":
    unittest.main()
