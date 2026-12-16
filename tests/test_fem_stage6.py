import unittest
import ast
from pathlib import Path
from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case
from engineering_validation.geometry.fem_validation import (
    cantilever_uniform_load_benchmark, convergence_audit, dispatch_member_capacity, audit_global_equilibrium,
    portal_frame_independent_benchmark, space_frame_3d_independent_benchmark, refine_canonical_model, run_automatic_refinement_study,
)

class FEMStage6Tests(unittest.TestCase):
    def test_cantilever_matches_analytical_solution(self):
        result=cantilever_uniform_load_benchmark()
        self.assertTrue(result["passed"],result)
        self.assertLess(result["relative_error"]["tip_deflection"],0.02)

    def test_convergence_requires_multiple_refinements(self):
        result=convergence_audit([
            {"level":1,"max_displacement_m":1.0,"max_stress_pa":100.0},
            {"level":2,"max_displacement_m":1.005,"max_stress_pa":101.0},
        ])
        self.assertTrue(result["converged"])
        with self.assertRaises(ValueError):
            convergence_audit([{"level":1}])

    def test_api_rp2a_fails_closed(self):
        result=dispatch_member_capacity("API RP 2A-LRFD",{}, {}, {})
        self.assertFalse(result["numerical_check_enabled"])
        self.assertEqual(result["status"],"BLOCKED_NOT_IMPLEMENTED")

    def test_global_equilibrium_audit_includes_distributed_load_and_reactions(self):
        profile={"profile_id":"P","section_shape":"PIPE","outer_diameter_m":0.4,"wall_thickness_m":0.02,"elastic_modulus_mpa":200000,"fy_mpa":355,"density_kg_m3":7850}
        model={"schema_version":"test","joints":[{"joint_id":"A","x_m":0.0,"y_m":0.0,"z_m":0.0},{"joint_id":"B","x_m":4.0,"y_m":0.0,"z_m":0.0}],"members":[{"member_id":"M","start_joint":"A","end_joint":"B","profile_id":"P","local_y_reference":"GLOBAL_Z","material_properties":{"elastic_modulus_mpa":200000,"density_kg_m3":7850}}],"profile_catalog":[profile]}
        assembly=assemble_global_stiffness(model)
        load=build_load_case(model,assembly,{"case_id":"Q","type":"LIVE","member_load_global_N_per_m":[0.0,0.0,-1000.0]})
        response=solve_load_case(assembly,load,{"A":[True]*6})
        audit=audit_global_equilibrium(model,assembly,load,response)
        self.assertTrue(audit["passed"],audit)
        self.assertLess(audit["normalized_force_residual"],1e-8)
        self.assertLess(audit["normalized_moment_residual"],1e-8)

    def test_stage6_page_and_home_navigation_parse(self):
        root=Path(__file__).parents[1]
        page=root/"ocean_intella"/"quacking_dolphin"/"pages"/"9_FEM_Validation_And_Design_Checks.py"
        home=root/"ocean_intella"/"quacking_dolphin"/"app.py"
        ast.parse(page.read_text(encoding="utf-8"))
        self.assertNotIn("\\\\n",page.read_text(encoding="utf-8"))
        self.assertIn("9_FEM_Validation_And_Design_Checks.py",home.read_text(encoding="utf-8"))
    def test_portal_frame_independent_reference(self):
        result=portal_frame_independent_benchmark()
        self.assertTrue(result["passed"],result)
        self.assertLessEqual(result["max_relative_error"],1e-6)

    def test_space_frame_3d_closed_form_reference(self):
        result=space_frame_3d_independent_benchmark()
        self.assertTrue(result["passed"],result)
        self.assertLessEqual(result["max_relative_error"],1e-6)

    def test_refinement_subdivides_geometry_and_re_solves(self):
        profile={"profile_id":"P","section_shape":"PIPE","outer_diameter_m":0.4,"wall_thickness_m":0.02,
                 "elastic_modulus_mpa":200000,"fy_mpa":355,"density_kg_m3":7850}
        model={"schema_version":"test","joints":[{"joint_id":"A","x_m":0.0,"y_m":0.0,"z_m":0.0},
                {"joint_id":"B","x_m":4.0,"y_m":0.0,"z_m":0.0}],
            "members":[{"member_id":"M","start_joint":"A","end_joint":"B","profile_id":"P",
                "local_y_reference":"GLOBAL_Z","material_properties":{"elastic_modulus_mpa":200000,"density_kg_m3":7850}}],
            "profile_catalog":[profile]}
        refined=refine_canonical_model(model,4)
        self.assertEqual(len(refined["members"]),4)
        self.assertEqual(len(refined["joints"]),5)
        result=run_automatic_refinement_study(model,[{"case_id":"Q","type":"LIVE",
            "member_load_global_N_per_m":[0,0,-1000]}],{"A":[True]*6},
            subdivision_levels=(1,2),station_levels=(11,21),tolerance=0.03)
        self.assertEqual(len(result["mesh_levels"]),2)
        self.assertIn("station_convergence",result)

    def test_aisc_screen_is_explicitly_preliminary(self):
        profile={"profile_id":"P","section_shape":"PIPE","outer_diameter_m":0.4,
                 "wall_thickness_m":0.02,"elastic_modulus_mpa":200000,"fy_mpa":355}
        member={"member_id":"M1","length_m":4.0,"material_properties":{"elastic_modulus_mpa":200000,"fy_mpa":355}}
        result=dispatch_member_capacity("AISC 360",member,profile,{"Pr_N":100000,"Mry_Nm":1000,"Mrz_Nm":1000})
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")
        self.assertGreater(result["unity_ratio"],0)
        self.assertIn("local buckling of HSS",result["omissions"])

if __name__=="__main__":
    unittest.main()
