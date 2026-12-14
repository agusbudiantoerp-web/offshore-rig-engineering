import math
import unittest
from engineering_validation.monopod_frequency_sensitivity import compare_soil_fit_frequencies


class MonopodFrequencySensitivityTests(unittest.TestCase):
    def test_notebook_frequency_pair_exposes_fit_variation(self):
        result = compare_soil_fit_frequencies(1.24, 2.73)
        self.assertAlmostEqual(result["k1_relative_change_percent"], -4.93270648, places=7)
        self.assertAlmostEqual(result["k_theta_relative_change_percent"], -24.59042066, places=7)
        self.assertLess(result["k_theta_relative_change_percent"], result["k1_relative_change_percent"])

    def test_same_frequency_has_zero_relative_change(self):
        result = compare_soil_fit_frequencies(1.24, 1.24)
        self.assertAlmostEqual(result["k1_relative_change_percent"], 0.0)
        self.assertAlmostEqual(result["k_theta_relative_change_percent"], 0.0)

    def test_rejects_out_of_domain_or_nonfinite_frequencies(self):
        for pair in ((1.24, 7.30), (-0.1, 1.24), (math.nan, 1.24)):
            with self.subTest(pair=pair):
                with self.assertRaises(ValueError):
                    compare_soil_fit_frequencies(*pair)


if __name__ == "__main__":
    unittest.main()
