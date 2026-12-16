import unittest

from engineering_validation.pipe_section import PipeSectionInputs, calculate_pipe_section


class PipeSectionInputValidationTests(unittest.TestCase):
    def test_numeric_string_inputs_are_normalized_before_arithmetic(self):
        result = calculate_pipe_section(PipeSectionInputs(
            steel_od_mm="508.0",
            steel_wall_thickness_mm="25.4",
            steel_density_kg_m3="7850",
            fbe_thickness_mm="0",
            concrete_thickness_mm="50",
        ))
        self.assertGreater(result["steel_area_m2"], 0.0)
        self.assertGreater(result["dry_mass_kg_per_m"], 0.0)

    def test_nonfinite_and_non_numeric_inputs_are_rejected(self):
        for value in ("not-a-number", float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "finite number"):
                    calculate_pipe_section(PipeSectionInputs(
                        steel_od_mm=value,
                        steel_wall_thickness_mm=20.0,
                        steel_density_kg_m3=7850.0,
                    ))

    def test_numeric_string_dimensions_obey_physical_validation(self):
        with self.assertRaisesRegex(ValueError, "less than half"):
            calculate_pipe_section(PipeSectionInputs(
                steel_od_mm="100",
                steel_wall_thickness_mm="50",
                steel_density_kg_m3="7850",
            ))


if __name__ == "__main__":
    unittest.main()
