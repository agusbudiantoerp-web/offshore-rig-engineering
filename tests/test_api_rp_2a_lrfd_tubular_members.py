import math
import unittest
from engineering_validation.api_rp_2a_lrfd_tubular_members import (
    api_rp_2a_lrfd_tubular_axial_check, axial_demands_from_fem_end_actions,
)


class APITubularAxialTests(unittest.TestCase):
    def base(self, **overrides):
        args = dict(outer_diameter_m=0.60, wall_thickness_m=0.020,
            area_m2=math.pi/4*(0.60**2-0.56**2),
            iy_m4=math.pi/64*(0.60**4-0.56**4),
            iz_m4=math.pi/64*(0.60**4-0.56**4),
            yield_strength_pa=355e6, elastic_modulus_pa=200e9,
            axial_tension_n=1.0e6, axial_compression_n=2.0e6,
            unbraced_length_y_m=8.0, unbraced_length_z_m=8.0,
            effective_length_factor_y=1.0, effective_length_factor_z=1.0)
        args.update(overrides)
        return api_rp_2a_lrfd_tubular_axial_check(**args)

    def test_tension_resistance_factor_and_utilization(self):
        r = self.base(axial_compression_n=0.0)
        t = r["tension"]
        self.assertEqual(t["gamma_R_t"], 1.05)
        self.assertAlmostEqual(t["utilization"],
            (1e6/r["input_basis"].get("unused",1)) / (355e6/1.05) * (1.0/(math.pi/4*(.6**2-.56**2))), places=9)
        self.assertEqual(r["compression"]["status"], "NOT_EVALUATED_ZERO_COMPRESSION_DEMAND")

    def test_column_and_local_buckling_values_are_exposed(self):
        r = self.base(axial_tension_n=0.0)
        c = r["compression"]
        self.assertEqual(c["gamma_R_c"], 1.18)
        self.assertEqual(c["Cx"], 0.3)
        self.assertGreater(c["representative_local_buckling_strength_fyc_Pa"], 0.0)
        self.assertGreater(c["representative_compressive_strength_fc_Pa"], 0.0)
        self.assertIn(c["column_buckling_branch"], ("EQUATION_13.2-5","EQUATION_13.2-6"))

    def test_compression_requires_explicit_effective_lengths(self):
        with self.assertRaises(ValueError):
            self.base(effective_length_factor_y=None)

    def test_hydrostatic_pressure_blocks_compression_equation(self):
        with self.assertRaises(NotImplementedError):
            self.base(hydrostatic_pressure_present=True)

    def test_out_of_range_local_buckling_geometry_is_blocked(self):
        with self.assertRaises(NotImplementedError):
            self.base(outer_diameter_m=1.0, wall_thickness_m=0.006)

    def test_fem_end_force_envelope_sign_convention(self):
        r = axial_demands_from_fem_end_actions([-100,0,0,0,0,0,100,0,0,0,0,0])
        self.assertEqual(r["axial_tension_N"],100)
        self.assertEqual(r["axial_compression_N"],0)
        c = axial_demands_from_fem_end_actions([100,0,0,0,0,0,-100,0,0,0,0,0])
        self.assertEqual(c["axial_compression_N"],100)


if __name__ == "__main__":
    unittest.main()
