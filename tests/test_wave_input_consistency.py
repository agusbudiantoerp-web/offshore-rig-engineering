import math
import unittest

from engineering_validation.wave_input_consistency import check_linear_wave_input_consistency


class WaveInputConsistencyTests(unittest.TestCase):
    def test_rounded_fixed_leg_inputs_are_reported_without_overwrite(self):
        result = check_linear_wave_input_consistency(
            period_s=15.4, depth_m=61.0, gravity_m_s2=9.81,
            supplied_wave_number_rad_m=0.0201,
            supplied_angular_frequency_rad_s=0.408,
        )
        self.assertEqual(result["status"], "WITHIN_ROUNDING_TOLERANCE")
        self.assertAlmostEqual(result["derived_wave_number_rad_m"], 0.02014643658, places=10)
        self.assertEqual(result["supplied_wave_number_relative_error"] > 0, True)

    def test_large_mismatch_requires_review(self):
        result = check_linear_wave_input_consistency(
            period_s=15.4, depth_m=61.0, gravity_m_s2=9.81,
            supplied_wave_number_rad_m=0.03,
            supplied_angular_frequency_rad_s=0.5,
        )
        self.assertEqual(result["status"], "REVIEW_REQUIRED")

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            check_linear_wave_input_consistency(
                period_s=15.4, depth_m=61.0, gravity_m_s2=9.81,
                supplied_wave_number_rad_m=math.nan,
                supplied_angular_frequency_rad_s=0.408,
            )


if __name__ == "__main__":
    unittest.main()
