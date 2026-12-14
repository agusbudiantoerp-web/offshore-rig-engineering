import unittest

from engineering_validation.pde_submerged_mass_audit import (
    audit_submerged_pipe_mass_consistency,
)


class PdeSubmergedMassAuditTests(unittest.TestCase):
    def setUp(self):
        self.inputs = {
            "outer_diameter_m": 0.762,
            "inner_diameter_m": 0.696,
            "steel_density_kg_m3": 7850.0,
            "water_density_kg_m3": 1025.0,
            "reported_submerged_mass_kg_m": 125.90,
        }

    def test_notebook_value_matches_bare_pipe_reference_within_one_percent(self):
        result = audit_submerged_pipe_mass_consistency(**self.inputs)
        self.assertEqual(result["status"], "MATCH")
        self.assertAlmostEqual(result["steel_mass_kg_m"], 593.2817615691663)
        self.assertAlmostEqual(result["displaced_water_mass_kg_m"], 467.4376494674417)
        self.assertAlmostEqual(result["reference_submerged_mass_kg_m"], 125.84411210172459)
        self.assertLess(result["relative_difference"], 0.001)

    def test_exact_reference_value_passes_at_zero_tolerance(self):
        inputs = dict(self.inputs, reported_submerged_mass_kg_m=125.84411210172459, relative_tolerance=1e-12)
        result = audit_submerged_pipe_mass_consistency(**inputs)
        self.assertEqual(result["status"], "MATCH")
        self.assertLess(result["relative_difference"], 1e-15)

    def test_relative_tolerance_boundary_is_inclusive(self):
        baseline = audit_submerged_pipe_mass_consistency(**self.inputs)
        threshold = baseline["relative_difference"]
        inputs = dict(self.inputs, relative_tolerance=threshold)
        result = audit_submerged_pipe_mass_consistency(**inputs)
        self.assertEqual(result["status"], "MATCH")
        self.assertEqual(result["relative_difference"], threshold)

    def test_material_mismatch_requires_review(self):
        inputs = dict(self.inputs, reported_submerged_mass_kg_m=150.0)
        result = audit_submerged_pipe_mass_consistency(**inputs)
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_invalid_diameter_order_is_rejected(self):
        with self.assertRaises(ValueError):
            audit_submerged_pipe_mass_consistency(**dict(self.inputs, inner_diameter_m=0.8))

    def test_nonpositive_density_is_rejected(self):
        with self.assertRaises(ValueError):
            audit_submerged_pipe_mass_consistency(**dict(self.inputs, steel_density_kg_m3=0.0))

    def test_nonfinite_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            audit_submerged_pipe_mass_consistency(**dict(self.inputs, water_density_kg_m3=float("inf")))

    def test_nonpositive_reference_submerged_mass_is_rejected(self):
        inputs = dict(self.inputs, inner_diameter_m=0.75)
        with self.assertRaises(ValueError):
            audit_submerged_pipe_mass_consistency(**inputs)

    def test_negative_tolerance_is_rejected(self):
        with self.assertRaises(ValueError):
            audit_submerged_pipe_mass_consistency(**dict(self.inputs, relative_tolerance=-0.1))


if ( __name__ == "__main__" ):
    unittest.main()
