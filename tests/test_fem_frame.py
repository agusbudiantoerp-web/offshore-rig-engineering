import unittest
import ast
from pathlib import Path
import numpy as np
from engineering_validation.geometry.fem_frame import (
    section_properties, local_axes, element_local_stiffness,
    element_transformation, assemble_global_stiffness, solve_displacements,
)

class FrameFEMFoundationTests(unittest.TestCase):
    def test_streamlit_page_syntax_and_canonical_model_handoff(self):
        page = Path(__file__).parents[1] / "ocean_intella" / "quacking_dolphin" / "pages" / "7_FEM_Structural_Analysis_Foundation.py"
        source = page.read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('st.session_state.get("main_structure_model")', source)
        self.assertIn("assemble_global_stiffness", source)
        self.assertIn("solve_displacements", source)

    def test_pipe_section_properties_match_closed_form(self):
        p={"section_shape":"PIPE","outer_diameter_m":1.0,"wall_thickness_m":0.02}
        r=section_properties(p)
        di=.96
        self.assertAlmostEqual(r["area_m2"],np.pi/4*(1-di**2))
        self.assertAlmostEqual(r["Iy_m4"],np.pi/64*(1-di**4))
        self.assertAlmostEqual(r["J_m4"],2*r["Iy_m4"])

    def test_box_section_properties_are_positive_and_symmetric_for_square(self):
        r=section_properties({"section_shape":"SHS","section_width_m":.4,"section_depth_m":.4,"wall_thickness_m":.02})
        self.assertGreater(r["area_m2"],0)
        self.assertAlmostEqual(r["Iy_m4"],r["Iz_m4"])
        self.assertGreater(r["J_m4"],0)

    def test_local_axes_are_orthonormal_and_right_handed(self):
        R=local_axes([0,0,0],[2,3,4],"GLOBAL_Z",17)
        np.testing.assert_allclose(R@R.T,np.eye(3),atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(R),1.0)

    def test_parallel_reference_axis_is_rejected(self):
        with self.assertRaises(ValueError):
            local_axes([0,0,0],[0,0,1],"GLOBAL_Z")

    def test_element_stiffness_is_symmetric(self):
        p=section_properties({"section_shape":"PIPE","outer_diameter_m":.5,"wall_thickness_m":.02})
        k=element_local_stiffness(3,p,200e9)
        np.testing.assert_allclose(k,k.T,atol=1e-5)
        self.assertEqual(k.shape,(12,12))

    def test_transform_preserves_energy_and_symmetry(self):
        R=local_axes([0,0,0],[1,2,3])
        T=element_transformation(R)
        self.assertEqual(T.shape,(12,12))
        np.testing.assert_allclose(T.T@T,np.eye(12),atol=1e-12)

    def test_cantilever_axial_displacement_matches_hand_solution(self):
        joints=[{"joint_id":"A","x_m":0,"y_m":0,"z_m":0},{"joint_id":"B","x_m":2,"y_m":0,"z_m":0}]
        profile={"profile_id":"P1","section_shape":"PIPE","outer_diameter_m":.2,"wall_thickness_m":.01,"elastic_modulus_mpa":200000}
        members=[{"member_id":"M1","start_joint":"A","end_joint":"B","profile_id":"P1","material_properties":{"elastic_modulus_mpa":200000},"local_y_reference":"GLOBAL_Z"}]
        model={"joints":joints,"members":members,"profile_catalog":[profile]}
        a=assemble_global_stiffness(model)
        out=solve_displacements(a,{"B":[10000,0,0,0,0,0]},{"A":[True]*6})
        A=section_properties(profile)["area_m2"]
        expected=10000*2/(200e9*A)
        self.assertAlmostEqual(out["joint_displacements"]["B"][0],expected,places=11)
        self.assertAlmostEqual(out["free_equilibrium_residual_ratio"],0.0,places=10)

    def test_cantilever_transverse_displacement_matches_euler_bernoulli(self):
        joints=[{"joint_id":"A","x_m":0,"y_m":0,"z_m":0},{"joint_id":"B","x_m":2,"y_m":0,"z_m":0}]
        p={"profile_id":"P1","section_shape":"PIPE","outer_diameter_m":.2,"wall_thickness_m":.01,"elastic_modulus_mpa":200000}
        m=[{"member_id":"M1","start_joint":"A","end_joint":"B","profile_id":"P1","material_properties":{"elastic_modulus_mpa":200000},"local_y_reference":"GLOBAL_Z"}]
        a=assemble_global_stiffness({"joints":joints,"members":m,"profile_catalog":[p]})
        out=solve_displacements(a,{"B":[0,1000,0,0,0,0]},{"A":[True]*6})
        I=section_properties(p)["Iz_m4"]
        expected=1000*2**3/(3*200e9*I)
        self.assertAlmostEqual(out["joint_displacements"]["B"][1],expected,places=10)

    def test_unrestrained_model_reports_singularity(self):
        joints=[{"joint_id":"A","x_m":0,"y_m":0,"z_m":0},{"joint_id":"B","x_m":1,"y_m":0,"z_m":0}]
        p={"profile_id":"P","section_shape":"PIPE","outer_diameter_m":.2,"wall_thickness_m":.01}
        model={"joints":joints,"members":[{"member_id":"M","start_joint":"A","end_joint":"B","profile_id":"P"}],"profile_catalog":[p]}
        with self.assertRaisesRegex(ValueError,"Singular"):
            solve_displacements(assemble_global_stiffness(model),{},{})

if __name__ == "__main__":
    unittest.main()
