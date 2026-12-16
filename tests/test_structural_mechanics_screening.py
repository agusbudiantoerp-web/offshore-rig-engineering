import unittest
from engineering_validation.geometry.structural_mechanics_screening import (
    mechanics_member_screen, tubular_member_diagnostics,
    tubular_joint_geometry_diagnostics, API_RP_2A_CLAUSE_TRACEABILITY,
)

class StructuralMechanicsScreeningTests(unittest.TestCase):
    def setUp(self):
        self.profile={"profile_id":"CHS","section_shape":"PIPE","outer_diameter_m":0.5,
          "wall_thickness_m":0.02,"elastic_modulus_mpa":200000,"fy_mpa":355,
          "fu_mpa":510}
        self.member={"member_id":"M1","length_m":4.0,
          "material_properties":{"elastic_modulus_mpa":200000,"fy_mpa":355,"fu_mpa":510}}

    def test_tension_compression_flexure_and_shear_are_reported_with_units(self):
        result=mechanics_member_screen(self.member,self.profile,
          {"tension_N":1e5,"compression_N":2e5,"My_Nm":1e4,"Mz_Nm":5e3,"shear_N":2e4})
        self.assertGreater(result["gross_tension_yield_capacity_N"],0)
        self.assertGreater(result["elastic_euler_buckling_load_governing_N"],0)
        self.assertGreater(result["elastic_yield_moment_about_y_Nm"],0)
        self.assertGreater(result["average_shear_stress_Pa"],0)
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")
        self.assertEqual(result["classification"],"GENERAL_MECHANICS_SCREEN_NOT_CODE_CHECK")
        self.assertIn("not an API RP 2A", " ".join(result["limitations"]))

    def test_net_rupture_only_when_net_area_and_fu_are_explicit(self):
        no_net=mechanics_member_screen(self.member,self.profile,{"tension_N":1000})
        self.assertIsNone(no_net["net_section_rupture"])
        with_net=mechanics_member_screen(self.member,self.profile,{"tension_N":1000,"net_area_m2":0.004})
        self.assertGreater(with_net["net_section_rupture"]["nominal_net_section_rupture_N"],0)

    def test_tubular_diagnostics_do_not_claim_collapse_capacity(self):
        result=tubular_member_diagnostics(self.profile,internal_pressure_pa=1e6,external_pressure_pa=2e6)
        self.assertAlmostEqual(result["diameter_to_thickness_D_over_t"],25.0)
        self.assertGreater(result["internal_pressure_hoop_stress_estimate_Pa"],0)
        self.assertEqual(result["external_pressure_collapse_check"],"NOT_IMPLEMENTED")
        self.assertEqual(result["api_rp_2a_status"],"BLOCKED_NOT_IMPLEMENTED")

    def test_tubular_joint_geometry_only(self):
        brace={"section_shape":"PIPE","outer_diameter_m":0.2,"wall_thickness_m":0.012}
        result=tubular_joint_geometry_diagnostics(self.profile,brace,45,gap_m=0.1)
        self.assertAlmostEqual(result["brace_to_chord_diameter_ratio_beta"],0.4)
        self.assertAlmostEqual(result["gap_over_chord_diameter"],0.2)
        self.assertEqual(result["joint_strength_check"],"NOT_IMPLEMENTED")

    def test_api_clause_matrix_has_no_invented_clause_numbers(self):
        self.assertGreaterEqual(len(API_RP_2A_CLAUSE_TRACEABILITY),8)
        self.assertTrue(all(row["clause_reference"] is None for row in API_RP_2A_CLAUSE_TRACEABILITY))
        self.assertTrue(all(row["status"]=="PENDING_LICENSED_CLAUSE_REVIEW" for row in API_RP_2A_CLAUSE_TRACEABILITY))

    def test_invalid_geometry_and_actions_are_rejected(self):
        with self.assertRaises(ValueError):
            tubular_member_diagnostics({"section_shape":"BOX"})
        with self.assertRaises(ValueError):
            tubular_joint_geometry_diagnostics(self.profile,self.profile,0)
        with self.assertRaises(ValueError):
            mechanics_member_screen(self.member,self.profile,{"tension_N":-1})

if __name__=="__main__":
    unittest.main()
