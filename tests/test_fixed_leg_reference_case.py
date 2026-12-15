import unittest
import numpy as np

from engineering_validation.benchmarks.fixed_leg_reference_case import (
    finite_depth_wave_number_si, evaluate_fixed_leg_reference_case,
)


class FixedLegReferenceCaseTests(unittest.TestCase):
    def test_dispersion_solution_closes(self):
        h, t = 61.0, 15.4
        k = finite_depth_wave_number_si(period_s=t, water_depth_m=h)
        omega = 2.0 * np.pi / t
        self.assertAlmostEqual(9.81 * k * np.tanh(k * h), omega**2, places=10)

    def test_member_loads_assemble_to_global_resultant(self):
        result = evaluate_fixed_leg_reference_case()
        self.assertEqual(len(result["member_loads"]), 52)
        self.assertEqual(result["model_class"], "ILLUSTRATIVE_REFERENCE_ONLY")
        self.assertGreater(result["global_resultant"]["force_magnitude_N"], 0.0)
        self.assertLess(result["global_resultant"]["endpoint_force_conservation_residual_N"], 1e-6)
        self.assertTrue(all(row["submerged_length_m"] >= 0 for row in result["member_loads"]))
        screening = result["wave_screening"]
        self.assertGreater(screening["relative_wave_height_H_over_h"], 0.0)
        self.assertGreater(screening["wave_steepness_H_over_L"], 0.0)
        self.assertGreater(screening["relative_depth_kh"], 0.0)
        self.assertAlmostEqual(
            screening["wave_steepness_H_over_L"],
            11.6 / screening["wavelength_m"], places=12)

    def test_quarter_period_has_distinct_inertia_phase_response(self):
        crest = evaluate_fixed_leg_reference_case(phase="crest")
        quarter = evaluate_fixed_leg_reference_case(phase="quarter_period")
        self.assertNotAlmostEqual(
            crest["global_resultant"]["force_magnitude_N"],
            quarter["global_resultant"]["force_magnitude_N"], places=3)

    def test_invalid_phase_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_fixed_leg_reference_case(phase="unknown")


if __name__ == "__main__":
    unittest.main()
