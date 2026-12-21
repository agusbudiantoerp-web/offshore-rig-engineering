import unittest
import ast
from pathlib import Path
import numpy as np
from engineering_validation.geometry.fem_frame import (
    section_properties, local_axes, element_local_stiffness,
    element_transformation, assemble_global_stiffness, solve_displacements,
    stiffness_condition_diagnostic, model_connectivity_diagnostic,
    model_geometry_quality_diagnostic, member_stiffness_scale_diagnostic,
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

    def test_rectangular_rhs_section_properties_match_independent_closed_form(self):
        # Independent annular-rectangle formulas for gross elastic properties.
        b, h, t = 0.60, 0.40, 0.02
        bi, hi = b - 2*t, h - 2*t
        bm, hm = b - t, h - t
        result = section_properties({
            "section_shape": "RHS",
            "section_width_m": b,
            "section_depth_m": h,
            "wall_thickness_m": t,
        })
        expected_area = b*h - bi*hi
        expected_iy = (b*h**3 - bi*hi**3) / 12.0
        expected_iz = (h*b**3 - hi*bi**3) / 12.0
        expected_j = 4.0*(bm*hm)**2 / (2.0*(bm+hm)/t)
        self.assertAlmostEqual(result["area_m2"], expected_area, places=14)
        self.assertAlmostEqual(result["Iy_m4"], expected_iy, places=14)
        self.assertAlmostEqual(result["Iz_m4"], expected_iz, places=14)
        self.assertAlmostEqual(result["J_m4"], expected_j, places=14)
        self.assertNotAlmostEqual(result["Iy_m4"], result["Iz_m4"], places=14)
        self.assertEqual(result["torsion_method"], "THIN_WALLED_BREdT_APPROX")

    def test_pipe_section_properties_match_independent_thick_wall_reference(self):
        do, t = 0.508, 0.0254
        di = do - 2*t
        result = section_properties({
            "section_shape": "PIPE",
            "outer_diameter_m": do,
            "wall_thickness_m": t,
        })
        expected_area = np.pi*(do**2-di**2)/4.0
        expected_i = np.pi*(do**4-di**4)/64.0
        self.assertAlmostEqual(result["area_m2"], expected_area, places=14)
        self.assertAlmostEqual(result["Iy_m4"], expected_i, places=14)
        self.assertAlmostEqual(result["Iz_m4"], expected_i, places=14)
        self.assertAlmostEqual(result["J_m4"], 2.0*expected_i, places=14)

    def test_section_properties_reject_wall_thickness_that_closes_section(self):
        invalid_profiles = [
            {"section_shape": "PIPE", "outer_diameter_m": 0.4, "wall_thickness_m": 0.2},
            {"section_shape": "RHS", "section_width_m": 0.4, "section_depth_m": 0.3, "wall_thickness_m": 0.15},
            {"section_shape": "SHS", "section_width_m": 0.4, "section_depth_m": 0.4, "wall_thickness_m": 0.21},
        ]
        for profile in invalid_profiles:
            with self.subTest(profile=profile):
                with self.assertRaises(ValueError):
                    section_properties(profile)

    def test_local_axes_are_orthonormal_and_right_handed(self):
        R=local_axes([0,0,0],[2,3,4],"GLOBAL_Z",17)
        np.testing.assert_allclose(R@R.T,np.eye(3),atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(R),1.0)

    def test_local_axes_reference_choices_and_section_roll_match_independent_basis(self):
        start = np.array([0.0, 0.0, 0.0])
        end = np.array([2.0, 0.0, 0.0])
        for reference in ("GLOBAL_Y", "GLOBAL_Z"):
            with self.subTest(reference=reference):
                rotation = local_axes(start, end, reference, 0.0)
                np.testing.assert_allclose(rotation[0], [1.0, 0.0, 0.0], atol=1e-12)
                np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-12)
                self.assertAlmostEqual(np.linalg.det(rotation), 1.0, places=12)

        # For an X-aligned member using global Z as the local-y reference,
        # the unrolled basis is ex=X, ey=Z, ez=-Y.
        unrolled = local_axes(start, end, "GLOBAL_Z", 0.0)
        np.testing.assert_allclose(unrolled, [
            [1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.0, -1.0, 0.0],
        ], atol=1e-12)
        rolled = local_axes(start, end, "GLOBAL_Z", 90.0)
        np.testing.assert_allclose(rolled, [
            [1.0, 0.0, 0.0],
            [0.0, -1.0, 0.0],
            [0.0, 0.0, -1.0],
        ], atol=1e-12)

    def test_circular_pipe_global_stiffness_is_invariant_to_section_roll(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 3.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {"profile_id": "P", "section_shape": "PIPE",
                   "outer_diameter_m": 0.5, "wall_thickness_m": 0.02}
        base_member = {"member_id": "M", "start_joint": "A", "end_joint": "B",
                       "profile_id": "P", "local_y_reference": "GLOBAL_Z"}
        base = assemble_global_stiffness({
            "joints": joints, "members": [{**base_member, "section_roll_deg": 0.0}],
            "profile_catalog": [profile],
        })["K_global_N_per_m"]
        rolled = assemble_global_stiffness({
            "joints": joints, "members": [{**base_member, "section_roll_deg": 37.0}],
            "profile_catalog": [profile],
        })["K_global_N_per_m"]
        np.testing.assert_allclose(rolled, base, rtol=1e-11, atol=1e-5)

    def test_rectangular_rhs_global_stiffness_changes_with_section_roll(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 3.0},
        ]
        profile = {"profile_id": "R", "section_shape": "RHS",
                   "section_width_m": 0.6, "section_depth_m": 0.3,
                   "wall_thickness_m": 0.02}
        member = {"member_id": "M", "start_joint": "A", "end_joint": "B",
                  "profile_id": "R", "local_y_reference": "GLOBAL_X"}
        base = assemble_global_stiffness({
            "joints": joints, "members": [{**member, "section_roll_deg": 0.0}],
            "profile_catalog": [profile],
        })["K_global_N_per_m"]
        rolled = assemble_global_stiffness({
            "joints": joints, "members": [{**member, "section_roll_deg": 90.0}],
            "profile_catalog": [profile],
        })["K_global_N_per_m"]
        self.assertGreater(np.linalg.norm(rolled - base), 1e-3)


    def test_geometry_diagnostic_reports_near_coincident_and_relative_short_members(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0000005, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "C", "x_m": 10.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "D", "x_m": 10.0, "y_m": 0.0, "z_m": 1.0},
        ]
        members = [
            {"member_id": "SHORT", "start_joint": "B", "end_joint": "C"},
            {"member_id": "LONG", "start_joint": "C", "end_joint": "D"},
        ]
        result = model_geometry_quality_diagnostic(
            joints, members, coincident_tolerance_m=1e-6,
            short_member_ratio=0.11,
        )
        self.assertEqual(result["near_coincident_joint_pairs"][0]["joint_pair"], ["A", "B"])
        self.assertEqual([x["member_id"] for x in result["short_member_candidates"]], ["LONG"])
        self.assertAlmostEqual(result["model_bounding_box_diagonal_m"], np.sqrt(101.0))
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_geometry_diagnostic_rejects_nonfinite_coordinates_and_zero_length_members(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            model_geometry_quality_diagnostic([
                {"joint_id": "A", "x_m": float("nan"), "y_m": 0, "z_m": 0}
            ], [])
        joints = [
            {"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
            {"joint_id": "B", "x_m": 0, "y_m": 0, "z_m": 0},
        ]
        with self.assertRaisesRegex(ValueError, "zero-length"):
            model_geometry_quality_diagnostic(
                joints, [{"member_id": "M", "start_joint": "A", "end_joint": "B"}]
            )


    def test_member_stiffness_scale_diagnostic_reports_axial_and_bending_spread(self):
        elements = [
            {"member_id": "STIFF", "length_m": 2.0, "E_pa": 200e9,
             "section_properties": {"area_m2": 0.02, "Iy_m4": 2e-4, "Iz_m4": 1e-4}},
            {"member_id": "FLEX", "length_m": 4.0, "E_pa": 200e9,
             "section_properties": {"area_m2": 0.01, "Iy_m4": 1e-5, "Iz_m4": 2e-5}},
        ]
        result = member_stiffness_scale_diagnostic(elements)
        self.assertAlmostEqual(result["axial_EA_over_L"]["max_to_min_ratio"], 4.0)
        self.assertEqual(result["axial_EA_over_L"]["maximum_member_id"], "STIFF")
        self.assertEqual(result["bending_12EIy_over_L3"]["maximum_member_id"], "STIFF")
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_member_stiffness_scale_diagnostic_handles_empty_model(self):
        result = member_stiffness_scale_diagnostic([])
        self.assertIsNone(result["axial_EA_over_L"]["max_to_min_ratio"])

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

    def test_three_member_portal_frame_satisfies_global_force_and_moment_equilibrium(self):
        # Two fixed-base columns and one beam form a stable multi-element portal.
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "C", "x_m": 4.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "D", "x_m": 4.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {
            "profile_id": "PORTAL_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.30, "wall_thickness_m": 0.015,
            "elastic_modulus_mpa": 200000.0,
        }
        members = [
            {"member_id": "COL_L", "start_joint": "A", "end_joint": "B",
             "profile_id": "PORTAL_PIPE", "local_y_reference": "GLOBAL_X"},
            {"member_id": "BEAM", "start_joint": "B", "end_joint": "C",
             "profile_id": "PORTAL_PIPE", "local_y_reference": "GLOBAL_Z"},
            {"member_id": "COL_R", "start_joint": "D", "end_joint": "C",
             "profile_id": "PORTAL_PIPE", "local_y_reference": "GLOBAL_X"},
        ]
        model = {"joints": joints, "members": members, "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        applied_force = np.array([10000.0, 0.0, 0.0])
        result = solve_displacements(
            assembly,
            {"C": [*applied_force, 0.0, 0.0, 0.0]},
            {"A": [True] * 6, "D": [True] * 6},
        )

        self.assertEqual(len(assembly["element_data"]), 3)
        self.assertEqual(set(result["reactions"]), {"A", "D"})
        reaction_force = np.zeros(3)
        reaction_moment_about_origin = np.zeros(3)
        joint_xyz = {j["joint_id"]: np.array([j["x_m"], j["y_m"], j["z_m"]]) for j in joints}
        for joint_id, values in result["reactions"].items():
            action = np.asarray(values, dtype=float)
            force = action[:3]
            reaction_force += force
            reaction_moment_about_origin += action[3:] + np.cross(joint_xyz[joint_id], force)

        applied_moment_about_origin = np.cross(joint_xyz["C"], applied_force)
        np.testing.assert_allclose(reaction_force + applied_force, np.zeros(3), rtol=1e-9, atol=1e-6)
        np.testing.assert_allclose(
            reaction_moment_about_origin + applied_moment_about_origin,
            np.zeros(3), rtol=1e-9, atol=1e-5,
        )
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)
        self.assertGreater(np.linalg.norm(result["reactions"]["A"][:3]), 0.0)
        self.assertGreater(np.linalg.norm(result["reactions"]["D"][:3]), 0.0)

    def test_unrestrained_model_reports_singularity(self):
        joints=[{"joint_id":"A","x_m":0,"y_m":0,"z_m":0},{"joint_id":"B","x_m":1,"y_m":0,"z_m":0}]
        p={"profile_id":"P","section_shape":"PIPE","outer_diameter_m":.2,"wall_thickness_m":.01}
        model={"joints":joints,"members":[{"member_id":"M","start_joint":"A","end_joint":"B","profile_id":"P"}],"profile_catalog":[p]}
        with self.assertRaisesRegex(ValueError,"Singular"):
            solve_displacements(assemble_global_stiffness(model),{},{})


    def test_solver_rejects_integer_restraint_flags_even_when_truthy(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 1.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {"profile_id": "P", "section_shape": "PIPE",
                   "outer_diameter_m": 0.2, "wall_thickness_m": 0.01}
        model = {"joints": joints, "members": [
            {"member_id": "M", "start_joint": "A", "end_joint": "B",
             "profile_id": "P", "local_y_reference": "GLOBAL_Y"}
        ], "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        with self.assertRaisesRegex(ValueError, "must be Boolean"):
            solve_displacements(assembly, {}, {
                "A": [1, True, True, True, True, True],
            })

    def test_solver_detects_unrestrained_rigid_torsion_mode(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 1.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {"profile_id": "P", "section_shape": "PIPE",
                   "outer_diameter_m": 0.2, "wall_thickness_m": 0.01}
        model = {"joints": joints, "members": [
            {"member_id": "M", "start_joint": "A", "end_joint": "B",
             "profile_id": "P", "local_y_reference": "GLOBAL_Y"}
        ], "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        # Both ends are translationally fixed and have bending rotations fixed,
        # but axial rotations are free at both ends: rigid torsion remains.
        pin_torsion = [True, True, True, False, True, True]
        with self.assertRaisesRegex(ValueError, "Singular"):
            solve_displacements(assembly, {}, {"A": pin_torsion, "B": pin_torsion})


    def test_model_connectivity_reports_components_isolated_and_duplicate_pairs(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 1.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "C", "x_m": 2.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "D", "x_m": 5.0, "y_m": 0.0, "z_m": 0.0},
        ]
        members = [
            {"member_id": "M1", "start_joint": "A", "end_joint": "B"},
            {"member_id": "M2", "start_joint": "B", "end_joint": "C"},
            {"member_id": "M3", "start_joint": "A", "end_joint": "B"},
        ]
        diagnostic = model_connectivity_diagnostic(joints, members)
        self.assertEqual(diagnostic["connected_component_count"], 2)
        self.assertEqual(diagnostic["isolated_joint_ids"], ["D"])
        self.assertEqual(diagnostic["duplicate_member_joint_pairs"], [
            {"joint_pair": ["A", "B"], "member_count": 2},
        ])
        self.assertFalse(diagnostic["topologically_connected"])
        self.assertEqual(diagnostic["diagnostic"], "GRAPH_CONNECTIVITY_ONLY")

    def test_model_connectivity_reports_single_connected_component(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 1.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "C", "x_m": 1.0, "y_m": 1.0, "z_m": 0.0},
        ]
        members = [
            {"member_id": "M1", "start_joint": "A", "end_joint": "B"},
            {"member_id": "M2", "start_joint": "B", "end_joint": "C"},
        ]
        diagnostic = model_connectivity_diagnostic(joints, members)
        self.assertTrue(diagnostic["topologically_connected"])
        self.assertEqual(diagnostic["connected_component_count"], 1)
        self.assertEqual(diagnostic["isolated_joint_ids"], [])

    def test_condition_diagnostic_reports_finite_scaled_condition_number(self):
        diagnostic = stiffness_condition_diagnostic(np.array([[4.0, 1.0], [1.0, 3.0]]))
        self.assertFalse(diagnostic["near_singular"])
        self.assertEqual(diagnostic["numerical_rank"], 2)
        self.assertTrue(np.isfinite(diagnostic["scaled_condition_number"]))
        self.assertEqual(
            diagnostic["diagnostic"],
            "DIAGONALLY_EQUILIBRATED_SYMMETRIC_EIGENVALUE_CHECK",
        )

    def test_condition_diagnostic_detects_internal_rank_deficiency(self):
        # Positive diagonal entries but linearly dependent rows model an
        # internal mechanism that a rigid-body restraint-rank check can miss.
        diagnostic = stiffness_condition_diagnostic(np.array([[1.0, 1.0], [1.0, 1.0]]))
        self.assertTrue(diagnostic["near_singular"])
        self.assertEqual(diagnostic["numerical_rank"], 1)
        self.assertTrue(np.isinf(diagnostic["scaled_condition_number"]))

    def test_condition_diagnostic_rejects_nonsymmetric_matrix(self):
        with self.assertRaisesRegex(ValueError, "not symmetric"):
            stiffness_condition_diagnostic(np.array([[2.0, 0.0], [1.0, 2.0]]))

    def test_circular_pipe_member_end_reversal_preserves_global_stiffness_response_and_reactions(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 2.0, "y_m": 3.0, "z_m": 4.0},
        ]
        profile = {
            "profile_id": "CIRCULAR_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.5, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
        }
        load = {"B": [12000.0, -8300.0, 4700.0, 2100.0, -1600.0, 900.0]}
        restraints = {"A": [True] * 6}
        outputs = []
        for start_joint, end_joint in (("A", "B"), ("B", "A")):
            member = {
                "member_id": "PIPE_1", "start_joint": start_joint,
                "end_joint": end_joint, "profile_id": "CIRCULAR_PIPE",
                "local_y_reference": "GLOBAL_Y", "section_roll_deg": 23.0,
            }
            assembly = assemble_global_stiffness({
                "joints": joints, "members": [member],
                "profile_catalog": [profile],
            })
            result = solve_displacements(assembly, load, restraints)
            outputs.append((assembly["K_global_N_per_m"], result))
        np.testing.assert_allclose(
            outputs[1][0], outputs[0][0], rtol=2e-11, atol=1e-5,
            err_msg="Reversing circular PIPE member ends changed global stiffness.",
        )
        for joint_id in ("A", "B"):
            np.testing.assert_allclose(
                outputs[1][1]["joint_displacements"][joint_id],
                outputs[0][1]["joint_displacements"][joint_id],
                rtol=2e-11, atol=1e-12,
            )
        np.testing.assert_allclose(
            outputs[1][1]["reactions"]["A"],
            outputs[0][1]["reactions"]["A"],
            rtol=2e-11, atol=1e-7,
        )

    def test_circular_pipe_global_response_and_reactions_are_invariant_to_local_frame_rotation(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 2.0, "y_m": 3.0, "z_m": 4.0},
        ]
        profile = {
            "profile_id": "CIRCULAR_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.5, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
        }
        load = {"B": [12000.0, -8300.0, 4700.0, 2100.0, -1600.0, 900.0]}
        restraints = {"A": [True] * 6}
        reference_displacements = None
        reference_reactions = None
        configurations = [
            ("GLOBAL_X", 0.0), ("GLOBAL_Y", 17.0),
            ("GLOBAL_Z", 73.0), ("GLOBAL_X", 121.0),
            ("GLOBAL_Y", 251.0),
        ]
        for local_y_reference, roll_deg in configurations:
            with self.subTest(reference=local_y_reference, roll=roll_deg):
                assembly = assemble_global_stiffness({
                    "joints": joints,
                    "members": [{
                        "member_id": "PIPE_1", "start_joint": "A",
                        "end_joint": "B", "profile_id": "CIRCULAR_PIPE",
                        "local_y_reference": local_y_reference,
                        "section_roll_deg": roll_deg,
                    }],
                    "profile_catalog": [profile],
                })
                result = solve_displacements(assembly, load, restraints)
                displacement = np.asarray(result["joint_displacements"]["B"], dtype=float)
                reaction = np.asarray(result["reactions"]["A"], dtype=float)
                self.assertTrue(np.all(np.isfinite(displacement)))
                self.assertTrue(np.all(np.isfinite(reaction)))
                if reference_displacements is None:
                    reference_displacements = displacement
                    reference_reactions = reaction
                else:
                    np.testing.assert_allclose(
                        displacement, reference_displacements, rtol=2e-11, atol=1e-12,
                        err_msg="Circular PIPE global displacement changed with local-frame choice.",
                    )
                    np.testing.assert_allclose(
                        reaction, reference_reactions, rtol=2e-11, atol=1e-7,
                        err_msg="Circular PIPE global reactions changed with local-frame choice.",
                    )

    def test_circular_pipe_global_stiffness_is_invariant_to_local_frame_rotation(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 2.0, "y_m": 3.0, "z_m": 4.0},
        ]
        profile = {
            "profile_id": "CIRCULAR_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.5,
            "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
        }
        reference = None
        configurations = [
            ("GLOBAL_X", 0.0),
            ("GLOBAL_Y", 17.0),
            ("GLOBAL_Z", 73.0),
            ("GLOBAL_X", 121.0),
            ("GLOBAL_Y", 251.0),
        ]
        for local_y_reference, roll_deg in configurations:
            member = {
                "member_id": "PIPE_1",
                "start_joint": "A",
                "end_joint": "B",
                "profile_id": "CIRCULAR_PIPE",
                "local_y_reference": local_y_reference,
                "section_roll_deg": roll_deg,
            }
            assembly = assemble_global_stiffness({
                "joints": joints,
                "members": [member],
                "profile_catalog": [profile],
            })
            matrix = assembly["K_global_N_per_m"]
            self.assertEqual(matrix.shape, (12, 12))
            self.assertTrue(np.all(np.isfinite(matrix)))
            np.testing.assert_allclose(matrix, matrix.T, rtol=1e-12, atol=1e-5)
            if reference is None:
                reference = matrix
            else:
                np.testing.assert_allclose(
                    matrix, reference, rtol=2e-12, atol=1e-5,
                    err_msg=(
                        "Circular PIPE stiffness must not depend on arbitrary "
                        "local transverse-axis reference or section roll."
                    ),
                )


    def test_rectangular_rhs_member_end_reversal_preserves_global_stiffness_with_physical_roll_adjustment(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 2.0, "y_m": 3.0, "z_m": 4.0},
        ]
        profile = {
            "profile_id": "RHS_REVERSAL", "section_shape": "RHS",
            "section_width_m": 0.6, "section_depth_m": 0.3,
            "wall_thickness_m": 0.02, "elastic_modulus_mpa": 200000.0,
        }
        assemblies = []
        # Reversing the member x-axis requires a 180-degree roll adjustment
        # to preserve the same physical local-y/local-z section directions.
        for start_joint, end_joint, roll in (
            ("A", "B", 23.0),
            ("B", "A", 203.0),
        ):
            model = {
                "joints": joints,
                "members": [{
                    "member_id": "RHS_1",
                    "start_joint": start_joint,
                    "end_joint": end_joint,
                    "profile_id": "RHS_REVERSAL",
                    "local_y_reference": "GLOBAL_Y",
                    "section_roll_deg": roll,
                }],
                "profile_catalog": [profile],
            }
            assemblies.append(assemble_global_stiffness(model))

        np.testing.assert_allclose(
            assemblies[1]["K_global_N_per_m"],
            assemblies[0]["K_global_N_per_m"],
            rtol=2e-11, atol=1e-5,
            err_msg=(
                "RHS global stiffness changed after member-end reversal "
                "despite preserving the physical section orientation."
            ),
        )
        for assembly in assemblies:
            matrix = assembly["K_global_N_per_m"]
            self.assertEqual(matrix.shape, (12, 12))
            self.assertTrue(np.all(np.isfinite(matrix)))
            np.testing.assert_allclose(matrix, matrix.T, rtol=1e-12, atol=1e-5)


    def test_rectangular_rhs_member_end_reversal_preserves_global_response_and_reactions_with_physical_roll_adjustment(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 2.0, "y_m": 3.0, "z_m": 4.0},
        ]
        profile = {
            "profile_id": "RHS_REVERSAL", "section_shape": "RHS",
            "section_width_m": 0.6, "section_depth_m": 0.3,
            "wall_thickness_m": 0.02, "elastic_modulus_mpa": 200000.0,
        }
        load = {"B": [12000.0, -8300.0, 4700.0, 2100.0, -1600.0, 900.0]}
        restraints = {"A": [True] * 6}
        results = []
        for start_joint, end_joint, roll in (
            ("A", "B", 23.0),
            ("B", "A", 203.0),
        ):
            assembly = assemble_global_stiffness({
                "joints": joints,
                "members": [{
                    "member_id": "RHS_1", "start_joint": start_joint,
                    "end_joint": end_joint, "profile_id": "RHS_REVERSAL",
                    "local_y_reference": "GLOBAL_Y", "section_roll_deg": roll,
                }],
                "profile_catalog": [profile],
            })
            result = solve_displacements(assembly, load, restraints)
            results.append((assembly["K_global_N_per_m"], result))

        np.testing.assert_allclose(
            results[1][0], results[0][0], rtol=2e-11, atol=1e-5,
            err_msg="RHS global stiffness changed despite preserving physical section orientation.",
        )
        for joint_id in ("A", "B"):
            np.testing.assert_allclose(
                results[1][1]["joint_displacements"][joint_id],
                results[0][1]["joint_displacements"][joint_id],
                rtol=2e-11, atol=1e-12,
            )
        np.testing.assert_allclose(
            results[1][1]["reactions"]["A"],
            results[0][1]["reactions"]["A"],
            rtol=2e-11, atol=1e-7,
        )

if __name__ == "__main__":
    unittest.main()
