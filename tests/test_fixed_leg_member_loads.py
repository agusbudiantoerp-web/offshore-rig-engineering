import unittest
import numpy as np

from engineering_validation.benchmarks.fixed_leg_member_loads import (
    airy_horizontal_kinematics,
    member_morison_wrench,
    assemble_member_wrenches,
    wrench_equilibrium_residual,
)


class FixedLegMemberLoadTests(unittest.TestCase):
    def test_air_wave_kinematics_surface_velocity_and_phase_acceleration(self):
        u, a = airy_horizontal_kinematics(
            np.array([0.0]), 0.0, wave_amplitude=1.0, omega=0.5,
            wave_number=0.02, water_depth=60.0,
        )
        self.assertGreater(u[0], 0)
        self.assertAlmostEqual(a[0], 0.0, places=14)

    def test_vertical_member_morison_force_and_endpoint_force_conservation(self):
        result = member_morison_wrench(
            np.array([0.0, 0.0, -60.0]), np.array([0.0, 0.0, 0.0]),
            diameter=5.5, cd=1.0, cm=2.0, rho=1031.0, water_depth=60.0,
            time=1.0, wave_amplitude=5.8, omega=0.408, wave_number=0.0201,
        )
        self.assertAlmostEqual(result["submerged_length"], 60.0, places=10)
        np.testing.assert_allclose(
            result["end_force_start"] + result["end_force_end"],
            result["force"], rtol=1e-12, atol=1e-8,
        )

    def test_dry_member_has_zero_hydrodynamic_wrench(self):
        result = member_morison_wrench(
            np.array([0.0, 0.0, 2.0]), np.array([0.0, 0.0, 10.0]),
            diameter=1.0, cd=1.0, cm=2.0, rho=1031.0, water_depth=60.0,
            time=0.0, wave_amplitude=1.0, omega=0.5, wave_number=0.02,
        )
        np.testing.assert_allclose(result["force"], np.zeros(3))
        np.testing.assert_allclose(result["moment"], np.zeros(3))

    def test_global_wrench_assembly_conserves_force(self):
        kwargs = dict(
            diameter=1.2, cd=1.0, cm=2.0, rho=1025.0, water_depth=50.0,
            time=1.2, wave_amplitude=2.0, omega=0.7, wave_number=0.03,
        )
        a = member_morison_wrench(np.array([0., 0., -50.]), np.array([0., 0., 0.]), **kwargs)
        b = member_morison_wrench(np.array([5., 0., -50.]), np.array([5., 0., 0.]), **kwargs)
        assembled = assemble_member_wrenches([a, b])
        np.testing.assert_allclose(assembled["force"], assembled["endpoint_force"], atol=1e-8)
        self.assertGreater(np.linalg.norm(assembled["moment"]), 0)

    def test_equilibrium_residual_closes_when_resistance_balances_load(self):
        r = wrench_equilibrium_residual(
            np.array([10., 0., 0.]), np.array([0., 0., 5.]),
            np.array([-10., 0., 0.]), np.array([0., 0., -5.]),
        )
        self.assertAlmostEqual(r["force_residual_norm_N"], 0.0)
        self.assertAlmostEqual(r["moment_residual_norm_Nm"], 0.0)


if __name__ == "__main__":
    unittest.main()
