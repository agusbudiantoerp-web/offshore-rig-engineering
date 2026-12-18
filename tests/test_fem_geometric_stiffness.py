import unittest
import numpy as np

from engineering_validation.geometry.fem_geometric_stiffness import (
    beam_column_geometric_stiffness_2d,
    pinned_pinned_euler_buckling_benchmark,
    column_end_restraint_buckling_benchmark,
    column_slenderness_sweep,
    cantilever_beam_column_tip_load_benchmark,
    cantilever_beam_column_sensitivity_sweep,
)


class BeamColumnGeometricStiffnessTests(unittest.TestCase):
    def test_matrix_matches_independent_closed_form_coefficients(self):
        length = 4.0
        axial = -120000.0  # compression is negative
        expected = axial / (30.0 * length) * np.array([
            [36.0, 3.0*length, -36.0, 3.0*length],
            [3.0*length, 4.0*length**2, -3.0*length, -length**2],
            [-36.0, -3.0*length, 36.0, -3.0*length],
            [3.0*length, -length**2, -3.0*length, 4.0*length**2],
        ])
        actual = beam_column_geometric_stiffness_2d(length, axial)
        np.testing.assert_allclose(actual, expected, rtol=0.0, atol=1e-12)

    def test_matrix_is_symmetric_and_scales_linearly_with_axial_force(self):
        base = beam_column_geometric_stiffness_2d(3.0, 50000.0)
        doubled = beam_column_geometric_stiffness_2d(3.0, 100000.0)
        np.testing.assert_allclose(base, base.T, atol=1e-12)
        np.testing.assert_allclose(doubled, 2.0*base, rtol=1e-13, atol=1e-12)

    def test_tension_and_compression_have_opposite_signs(self):
        tension = beam_column_geometric_stiffness_2d(2.0, 100000.0)
        compression = beam_column_geometric_stiffness_2d(2.0, -100000.0)
        np.testing.assert_allclose(compression, -tension, atol=1e-12)
        self.assertGreater(np.linalg.norm(tension), 0.0)

    def test_zero_axial_force_returns_zero_matrix(self):
        result = beam_column_geometric_stiffness_2d(2.0, 0.0)
        np.testing.assert_array_equal(result, np.zeros((4, 4)))

    def test_invalid_length_and_nonfinite_force_are_rejected(self):
        for length in (0.0, -1.0, float("nan"), float("inf")):
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    beam_column_geometric_stiffness_2d(length, 1.0)
        for axial in (float("nan"), float("inf"), -float("inf")):
            with self.subTest(axial=axial):
                with self.assertRaises(ValueError):
                    beam_column_geometric_stiffness_2d(1.0, axial)


class PinnedPinnedEulerBucklingBenchmarkTests(unittest.TestCase):
    def test_mesh_refinement_converges_to_euler_critical_load(self):
        result = pinned_pinned_euler_buckling_benchmark()
        self.assertEqual(
            result["benchmark"],
            "PINNED_PINNED_EULER_COLUMN_GEOMETRIC_STIFFNESS",
        )
        self.assertEqual(
            result["reference"],
            "P_CR = PI^2 E I / L^2",
        )
        self.assertTrue(result["error_reduces_with_refinement"])
        self.assertLess(result["finest_mesh_relative_error"], 1e-4)
        self.assertGreater(result["mesh_results"][0]["relative_error"], 0.20)
        self.assertLess(result["mesh_results"][2]["relative_error"], 0.001)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_benchmark_records_analytical_and_numerical_loads(self):
        result = pinned_pinned_euler_buckling_benchmark(
            elastic_modulus_pa=210e9,
            second_moment_m4=1.2e-4,
            length_m=5.0,
            element_counts=(2, 4, 8),
        )
        expected = np.pi**2 * 210e9 * 1.2e-4 / 5.0**2
        self.assertAlmostEqual(result["analytical_critical_load_N"], expected)
        self.assertEqual([x["element_count"] for x in result["mesh_results"]], [2, 4, 8])

    def test_invalid_benchmark_inputs_are_rejected(self):
        invalid_cases = [
            {"elastic_modulus_pa": 0.0},
            {"second_moment_m4": -1.0},
            {"length_m": float("inf")},
            {"element_counts": ()},
            {"element_counts": (2, 2)},
            {"element_counts": (2, 0)},
            {"element_counts": (True, 4)},
        ]
        for kwargs in invalid_cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    pinned_pinned_euler_buckling_benchmark(**kwargs)



class CantileverBeamColumnTipLoadBenchmarkTests(unittest.TestCase):
    def test_one_element_matches_independent_exact_beam_column_solution(self):
        result = cantilever_beam_column_tip_load_benchmark()
        self.assertEqual(
            result["benchmark"], "ONE_ELEMENT_CANTILEVER_BEAM_COLUMN_TIP_LOAD"
        )
        self.assertEqual(result["element_count"], 1)
        self.assertLess(result["stability_parameter_kL"], np.pi / 2.0)
        self.assertGreater(result["numerical_tip_deflection_m"], 0.0)
        self.assertGreater(result["analytical_tip_deflection_m"], 0.0)
        self.assertLess(result["relative_error"], 5e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_lateral_load_scales_linearly_and_reverses_deflection(self):
        base = cantilever_beam_column_tip_load_benchmark(lateral_tip_load_N=1000.0)
        doubled = cantilever_beam_column_tip_load_benchmark(lateral_tip_load_N=2000.0)
        reversed_load = cantilever_beam_column_tip_load_benchmark(
            lateral_tip_load_N=-1000.0
        )
        self.assertAlmostEqual(
            doubled["numerical_tip_deflection_m"],
            2.0 * base["numerical_tip_deflection_m"],
            places=14,
        )
        self.assertAlmostEqual(
            reversed_load["numerical_tip_deflection_m"],
            -base["numerical_tip_deflection_m"],
            places=14,
        )

    def test_invalid_and_above_critical_compression_are_rejected(self):
        for kwargs in (
            {"elastic_modulus_pa": 0.0},
            {"second_moment_m4": -1.0},
            {"length_m": float("nan")},
            {"axial_force_N": 1000.0},
            {"axial_force_N": 0.0},
            {"lateral_tip_load_N": 0.0},
            {"axial_force_N": -((np.pi / 2.0)**2 * 200e9 * 8e-5 / 3.0**2)},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    cantilever_beam_column_tip_load_benchmark(**kwargs)



class CantileverBeamColumnSensitivitySweepTests(unittest.TestCase):
    def test_deflection_amplification_increases_toward_critical_load(self):
        result = cantilever_beam_column_sensitivity_sweep(
            compression_ratios=(0.0, 0.5, 0.9, 0.98, 0.995),
            element_counts=(1, 4, 16, 32),
        )
        rows = result["compression_sweep"]
        amplifications = [row["amplification_vs_zero_compression"] for row in rows]
        self.assertAlmostEqual(amplifications[0], 1.0, places=14)
        self.assertTrue(all(b > a for a, b in zip(amplifications, amplifications[1:])))
        self.assertGreater(amplifications[-1], 50.0)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_near_critical_response_requires_mesh_refinement(self):
        result = cantilever_beam_column_sensitivity_sweep(
            compression_ratios=(0.995,),
            element_counts=(1, 2, 4, 8, 16, 32),
        )
        row = result["compression_sweep"][0]
        errors = [item["relative_error"] for item in row["mesh_results"]]
        self.assertGreater(errors[0], 0.5)
        self.assertTrue(all(b < a for a, b in zip(errors, errors[1:])))
        self.assertLess(errors[-1], 2e-6)

    def test_default_sweep_records_critical_load_and_mesh_error(self):
        result = cantilever_beam_column_sensitivity_sweep()
        self.assertAlmostEqual(
            result["cantilever_euler_critical_load_N"], 4.3864908449e6, delta=1.0
        )
        first = result["compression_sweep"][0]
        self.assertEqual(first["compression_ratio"], 0.0)
        self.assertAlmostEqual(
            first["analytical_tip_deflection_m"],
            result["linear_tip_deflection_m"],
            places=14,
        )
        self.assertLess(first["finest_mesh_relative_error"], 1e-10)

    def test_invalid_ratios_and_meshes_are_rejected(self):
        for kwargs in (
            {"compression_ratios": ()},
            {"compression_ratios": (-0.1,)},
            {"compression_ratios": (1.0,)},
            {"compression_ratios": (0.2, 0.2)},
            {"element_counts": ()},
            {"element_counts": (1, 1)},
            {"element_counts": (0, 2)},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    cantilever_beam_column_sensitivity_sweep(**kwargs)


class ColumnEndRestraintBucklingBenchmarkTests(unittest.TestCase):
    def test_classical_end_restraint_cases_match_analytical_roots(self):
        expected_roots = {
            "fixed-free": np.pi / 2.0,
            "fixed-pinned": 4.493409457909064,
            "fixed-fixed": 2.0 * np.pi,
        }
        for restraint, root in expected_roots.items():
            with self.subTest(restraint=restraint):
                result = column_end_restraint_buckling_benchmark(
                    restraint, element_counts=(2, 4, 8, 16)
                )
                expected_load = root**2 * 200e9 * 8e-5 / 3.0**2
                self.assertAlmostEqual(result["analytical_critical_load_N"], expected_load)
                self.assertTrue(result["error_reduces_with_refinement"])
                self.assertLess(result["finest_mesh_relative_error"], 1e-4)
                self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_multiple_slenderness_lengths_preserve_analytical_scaling(self):
        short = column_end_restraint_buckling_benchmark(
            "fixed-free", length_m=2.0, element_counts=(4, 8, 16)
        )
        long = column_end_restraint_buckling_benchmark(
            "fixed-free", length_m=4.0, element_counts=(4, 8, 16)
        )
        self.assertAlmostEqual(
            short["analytical_critical_load_N"] / long["analytical_critical_load_N"],
            4.0,
        )
        for result in (short, long):
            self.assertTrue(result["error_reduces_with_refinement"])
            self.assertLess(result["finest_mesh_relative_error"], 1e-4)

    def test_invalid_restraints_and_meshes_are_rejected(self):
        for kwargs in (
            {"boundary_condition": "free-free"},
            {"boundary_condition": "fixed-fixed", "element_counts": (1, 2)},
            {"boundary_condition": "fixed-free", "element_counts": (2, 2)},
            {"boundary_condition": "fixed-free", "element_counts": (0, 4)},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    column_end_restraint_buckling_benchmark(**kwargs)


class ColumnSlendernessSweepTests(unittest.TestCase):
    def test_multiple_material_and_section_cases_follow_nondimensional_euler_scaling(self):
        cases = [
            {
                "case_id": "steel-tube-short",
                "material_label": "steel-E200",
                "section_label": "tube-A",
                "elastic_modulus_pa": 200e9,
                "area_m2": 0.012,
                "second_moment_m4": 8.0e-5,
                "length_m": 3.0,
            },
            {
                "case_id": "steel-tube-long",
                "material_label": "steel-E210",
                "section_label": "tube-B",
                "elastic_modulus_pa": 210e9,
                "area_m2": 0.018,
                "second_moment_m4": 1.5e-4,
                "length_m": 6.0,
            },
            {
                "case_id": "aluminium-section",
                "material_label": "aluminium-E70",
                "section_label": "box-C",
                "elastic_modulus_pa": 70e9,
                "area_m2": 0.009,
                "second_moment_m4": 4.5e-5,
                "length_m": 4.0,
            },
        ]
        result = column_slenderness_sweep(
            cases, boundary_condition="fixed-pinned", element_counts=(4, 8, 16)
        )
        self.assertTrue(result["nondimensional_scaling_valid"])
        self.assertEqual(len(result["cases"]), 3)
        for row in result["cases"]:
            self.assertGreater(row["slenderness_KL_over_r"], 0.0)
            self.assertLess(row["normalized_stress_relative_error"], 1e-12)
            self.assertLess(row["finest_mesh_relative_error"], 1e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_slenderness_sweep_rejects_invalid_or_duplicate_cases(self):
        valid = {
            "case_id": "A",
            "elastic_modulus_pa": 200e9,
            "area_m2": 0.01,
            "second_moment_m4": 1e-4,
            "length_m": 3.0,
        }
        for cases in (
            [],
            [dict(valid, area_m2=0.0)],
            [valid, dict(valid)],
            ["not-a-case"],
            [dict(valid, length_m=float("nan"))],
        ):
            with self.subTest(cases=cases):
                with self.assertRaises(ValueError):
                    column_slenderness_sweep(cases)



class FrameElementGeometricStiffness3DTests(unittest.TestCase):
    def test_local_12_by_12_matrix_has_two_consistent_bending_planes(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
        )
        length, axial = 4.0, -120000.0
        plane = beam_column_geometric_stiffness_2d(length, axial)
        actual = frame_element_geometric_stiffness_3d(length, axial)
        self.assertEqual(actual.shape, (12, 12))
        np.testing.assert_allclose(actual, actual.T, rtol=0.0, atol=1e-12)
        np.testing.assert_allclose(
            actual[np.ix_([1, 5, 7, 11], [1, 5, 7, 11])],
            plane, rtol=0.0, atol=1e-12,
        )
        sign = np.diag([1.0, -1.0, 1.0, -1.0])
        np.testing.assert_allclose(
            actual[np.ix_([2, 4, 8, 10], [2, 4, 8, 10])],
            sign @ plane @ sign, rtol=0.0, atol=1e-12,
        )
        self.assertEqual(np.count_nonzero(actual[[0, 3, 6, 9], :]), 0)

    def test_matrix_zero_force_scaling_and_sign_reversal(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
        )
        zero = frame_element_geometric_stiffness_3d(3.0, 0.0)
        tension = frame_element_geometric_stiffness_3d(3.0, 50000.0)
        compression = frame_element_geometric_stiffness_3d(3.0, -50000.0)
        doubled = frame_element_geometric_stiffness_3d(3.0, 100000.0)
        np.testing.assert_array_equal(zero, np.zeros((12, 12)))
        np.testing.assert_allclose(compression, -tension, atol=1e-12)
        np.testing.assert_allclose(doubled, 2.0*tension, rtol=1e-13, atol=1e-12)

    def test_invalid_3d_geometric_stiffness_inputs_are_rejected(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
        )
        for length, axial in ((0.0, 1.0), (-1.0, 1.0), (float("nan"), 1.0),
                              (1.0, float("inf"))):
            with self.subTest(length=length, axial=axial):
                with self.assertRaises(ValueError):
                    frame_element_geometric_stiffness_3d(length, axial)


    def test_matrix_matches_independent_closed_form_coefficients(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
        )
        L, N = 2.5, -75000.0
        c = N / (30.0 * L)
        expected_plane = c * np.array([
            [36.0, 3.0*L, -36.0, 3.0*L],
            [3.0*L, 4.0*L**2, -3.0*L, -L**2],
            [-36.0, -3.0*L, 36.0, -3.0*L],
            [3.0*L, -L**2, -3.0*L, 4.0*L**2],
        ])
        actual = frame_element_geometric_stiffness_3d(L, N)
        np.testing.assert_allclose(
            actual[np.ix_([1, 5, 7, 11], [1, 5, 7, 11])],
            expected_plane, rtol=1e-14, atol=1e-12,
        )
        signs = np.diag([1.0, -1.0, 1.0, -1.0])
        np.testing.assert_allclose(
            actual[np.ix_([2, 4, 8, 10], [2, 4, 8, 10])],
            signs @ expected_plane @ signs, rtol=1e-14, atol=1e-12,
        )

    def test_global_transform_matches_fem_frame_convention_and_preserves_spectrum(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
            transform_frame_geometric_stiffness_3d,
        )
        from engineering_validation.geometry.fem_frame import element_transformation
        local = frame_element_geometric_stiffness_3d(3.7, -95000.0)
        a, b = np.deg2rad(31.0), np.deg2rad(-22.0)
        rz = np.array([[np.cos(a), -np.sin(a), 0.0],
                       [np.sin(a), np.cos(a), 0.0],
                       [0.0, 0.0, 1.0]])
        ry = np.array([[np.cos(b), 0.0, np.sin(b)],
                       [0.0, 1.0, 0.0],
                       [-np.sin(b), 0.0, np.cos(b)]])
        rotation = ry @ rz
        actual = transform_frame_geometric_stiffness_3d(local, rotation)
        T = element_transformation(rotation)
        np.testing.assert_allclose(actual, T.T @ local @ T, rtol=1e-13, atol=1e-10)
        np.testing.assert_allclose(actual, actual.T, atol=1e-10)
        np.testing.assert_allclose(
            np.linalg.eigvalsh(actual), np.linalg.eigvalsh(local),
            rtol=1e-11, atol=1e-9,
        )

    def test_global_transform_rejects_improper_rotation(self):
        from engineering_validation.geometry.fem_geometric_stiffness import (
            frame_element_geometric_stiffness_3d,
            transform_frame_geometric_stiffness_3d,
        )
        local = frame_element_geometric_stiffness_3d(2.0, -1.0)
        with self.assertRaises(ValueError):
            transform_frame_geometric_stiffness_3d(local, np.diag([1.0, 1.0, -1.0]))

if __name__ == "__main__":
    unittest.main()
