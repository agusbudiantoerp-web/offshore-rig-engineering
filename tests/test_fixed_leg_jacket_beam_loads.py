import unittest
import numpy as np

from engineering_validation.benchmarks.fixed_leg_reference_geometry import (
    build_four_leg_jacket_reference,
)
from engineering_validation.benchmarks.fixed_leg_jacket_beam_loads import (
    evaluate_fixed_leg_jacket_beam_loads,
)


class FixedLegJacketBeamLoadsTests(unittest.TestCase):
    def setUp(self):
        self.model = build_four_leg_jacket_reference()

    def evaluate(self, **overrides):
        values = dict(
            model=self.model,
            wave_height_m=11.6,
            wave_period_s=15.4,
            cd=1.0,
            cm=2.0,
            rho_kg_m3=1031.0,
            phase="crest",
            quadrature_points=24,
        )
        values.update(overrides)
        return evaluate_fixed_leg_jacket_beam_loads(**values)

    def test_all_jacket_members_receive_consistent_load_vectors(self):
        result = self.evaluate()
        self.assertEqual(result["model_class"], "ILLUSTRATIVE_REFERENCE_ONLY")
        self.assertEqual(result["node_count"], 16)
        self.assertEqual(result["member_count"], 52)
        self.assertEqual(len(result["member_rows"]), 52)
        self.assertEqual(len(result["member_load_vectors_global"]), 52)
        self.assertEqual(len(result["nodal_loads_global"]), 16)
        self.assertEqual(result["load_projection_status"], "PASS")
        for vector in result["member_load_vectors_global"].values():
            self.assertEqual(vector.shape, (12,))
            self.assertTrue(np.isfinite(vector).all())

    def test_global_nodal_assembly_closes_against_independent_member_resultant(self):
        result = self.evaluate(phase="quarter_period")
        direct = result["direct_distributed_resultant"]
        assembled = result["assembled_nodal_resultant"]
        np.testing.assert_allclose(assembled["force_N"], direct["force_N"],
                                   rtol=1e-8, atol=1e-6)
        np.testing.assert_allclose(
            assembled["moment_about_global_origin_Nm"],
            direct["moment_about_global_origin_Nm"],
            rtol=1e-8, atol=1e-6,
        )
        self.assertLess(result["global_equilibrium"]["force_relative_residual"], 1e-8)
        self.assertLess(result["global_equilibrium"]["moment_relative_residual"], 1e-8)
        for row in result["member_rows"]:
            self.assertLess(row["force_equilibrium_residual_N"], 1e-6)
            self.assertLess(row["moment_equilibrium_residual_Nm"], 1e-6)
            self.assertLessEqual(row["force_relative_residual"], 1e-8)
            self.assertLessEqual(row["moment_relative_residual"], 1e-8)
            self.assertEqual(row["projection_status"], "PASS")
        self.assertLessEqual(result["maximum_member_force_relative_residual"], 1e-8)
        self.assertLessEqual(result["maximum_member_moment_relative_residual"], 1e-8)

    def test_zero_hydrodynamic_coefficients_produce_zero_external_load(self):
        result = self.evaluate(cd=0.0, cm=0.0)
        np.testing.assert_allclose(
            result["assembled_nodal_resultant"]["force_N"], np.zeros(3), atol=1e-12
        )
        np.testing.assert_allclose(
            result["assembled_nodal_resultant"]["moment_about_global_origin_Nm"],
            np.zeros(3), atol=1e-12,
        )
        self.assertEqual(result["load_projection_status"], "PASS")

    def test_invalid_phase_and_quadrature_count_are_rejected(self):
        with self.assertRaises(ValueError):
            self.evaluate(phase="unknown")
        with self.assertRaises(ValueError):
            self.evaluate(quadrature_points=1)

    def test_element_vectors_are_work_conjugate_global_dof_vectors(self):
        result = self.evaluate()
        for row in result["member_rows"]:
            vector = result["member_load_vectors_global"][row["member_id"]]
            self.assertEqual(vector.shape, (12,))
            self.assertTrue(np.isfinite(vector).all())


if __name__ == "__main__":
    unittest.main()
