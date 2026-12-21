import unittest
import ast
from pathlib import Path
import numpy as np

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.main_structure_model import build_custom_pipe_rack, build_template
from engineering_validation.geometry.fem_load_cases import (
    wave_number, build_load_case, solve_load_case, member_stress_envelope, combine_load_cases,
)
from engineering_validation.geometry.fem_advanced_stress import recover_member_force_diagrams, deform_member_coordinates
from engineering_validation.geometry.fem_report_exports import export_fem_pdf, export_fem_xlsx, export_fem_docx

class FEMLoadCaseTests(unittest.TestCase):
    def test_load_case_module_has_no_shadowed_top_level_definitions(self):
        source = Path(__file__).resolve().parents[1] / "engineering_validation" / "geometry" / "fem_load_cases.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        names = [
            node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        self.assertEqual(duplicates, [], f"Duplicate top-level definitions shadow implementations: {duplicates}")

    def setUp(self):
        self.profile={"profile_id":"P1","section_shape":"PIPE","outer_diameter_m":0.4,
            "wall_thickness_m":0.02,"elastic_modulus_mpa":200000,"density_kg_m3":7850}
        self.model={"schema_version":"2.1","joints":[
            {"joint_id":"A","x_m":0.0,"y_m":0.0,"z_m":-10.0},
            {"joint_id":"B","x_m":0.0,"y_m":0.0,"z_m":0.0}],
            "members":[{"member_id":"M1","start_joint":"A","end_joint":"B","profile_id":"P1",
                "local_y_reference":"GLOBAL_X","material_properties":{"elastic_modulus_mpa":200000,
                "density_kg_m3":7850}}],
            "profile_catalog":[self.profile]}
        self.assembly=assemble_global_stiffness(self.model)
        self.restraints={"A":[True]*6}

    def test_distributed_load_reactions_and_tip_deflection_match_closed_form(self):
        q = 100.0
        length = 10.0
        case = build_load_case(self.model, self.assembly, {
            "case_id": "LQ1", "type": "LIVE",
            "member_load_global_N_per_m": [q, 0.0, 0.0],
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        reaction = np.asarray(result["support_reactions"]["A"])
        inertia = self.assembly["element_data"][0]["section_properties"]["Iz_m4"]
        modulus = self.assembly["element_data"][0]["E_pa"]
        self.assertAlmostEqual(abs(reaction[0]), q*length, places=7)
        self.assertAlmostEqual(abs(reaction[4]), q*length**2/2.0, places=6)
        expected_tip = q*length**4/(8.0*modulus*inertia)
        self.assertAlmostEqual(result["joint_displacements"]["B"][0], expected_tip, places=10)
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

    def test_solver_rejects_all_free_supports_before_matrix_solve(self):
        case = build_load_case(self.model, self.assembly, {"case_id": "D_FREE", "type": "DEAD"})
        with self.assertRaisesRegex(ValueError, "rigid-body modes"):
            solve_load_case(self.assembly, case, {})

    def test_load_case_solver_rejects_non_boolean_restraint_flags(self):
        case = build_load_case(self.model, self.assembly, {"case_id": "D1", "type": "DEAD"})
        with self.assertRaisesRegex(ValueError, "must be Boolean"):
            solve_load_case(self.assembly, case, {"A": [1, True, True, True, True, True]})

    def test_wave_number_satisfies_finite_depth_dispersion(self):
        T=10.0; h=40.0; k=wave_number(T,h)
        omega=2*np.pi/T
        self.assertAlmostEqual(9.80665*k*np.tanh(k*h),omega**2,places=9)

    def test_wind_load_rejects_nonfinite_parameters(self):
        for field, value in (("air_density_kg_m3", float("nan")),
                             ("wind_speed_m_s", float("inf")),
                             ("drag_coefficient", float("nan"))):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "finite"):
                    build_load_case(self.model, self.assembly, {
                        "case_id": "W_BAD", "type": "WIND", field: value,
                    })

    def test_wave_morison_rejects_nonfinite_parameters(self):
        for field, value in (("water_density_kg_m3", float("nan")),
                             ("Cd", float("inf")), ("Cm", float("nan")),
                             ("current_speed_m_s", float("inf")),
                             ("phase_rad", float("nan"))):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "finite"):
                    build_load_case(self.model, self.assembly, {
                        "case_id": "H_BAD", "type": "WAVE_MORISON",
                        "water_depth_m": 10, "wave_height_m": 2,
                        "wave_period_s": 8, field: value,
                    })

    def test_multi_support_portal_distributed_load_reactions_satisfy_global_equilibrium(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "C", "x_m": 4.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "D", "x_m": 4.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {
            "profile_id": "PORTAL_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.30, "wall_thickness_m": 0.015,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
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
        qx = 100.0
        load_case = build_load_case(model, assembly, {
            "case_id": "PORTAL_LIVE_X", "type": "LIVE",
            "member_load_global_N_per_m": [qx, 0.0, 0.0],
        })
        result = solve_load_case(
            assembly, load_case,
            {"A": [True] * 6, "D": [True] * 6},
        )

        # The global resultant is q times total member length (3 + 4 + 3 m).
        applied_force = np.array([qx * 10.0, 0.0, 0.0])
        # First moment of the line load about the global origin:
        # columns: q*(1.5*3) each; beam: q*(3*4), about global Y.
        applied_moment = np.array([0.0, qx * (1.5*3.0 + 3.0*4.0 + 1.5*3.0), 0.0])
        coordinates = {j["joint_id"]: np.array([j["x_m"], j["y_m"], j["z_m"]]) for j in joints}
        reaction_force = np.zeros(3)
        reaction_moment = np.zeros(3)
        for joint_id, values in result["support_reactions"].items():
            action = np.asarray(values, dtype=float)
            reaction_force += action[:3]
            reaction_moment += action[3:] + np.cross(coordinates[joint_id], action[:3])

        np.testing.assert_allclose(reaction_force + applied_force, np.zeros(3), rtol=1e-9, atol=1e-5)
        np.testing.assert_allclose(reaction_moment + applied_moment, np.zeros(3), rtol=1e-9, atol=1e-4)
        self.assertEqual(set(result["support_reactions"]), {"A", "D"})
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)

    def test_dead_load_is_consistent_element_load_and_solves(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"D1","type":"DEAD"})
        self.assertEqual(len(case["element_loads_local"]["M1"]),12)
        result=solve_load_case(self.assembly,case,self.restraints)
        self.assertGreater(abs(result["joint_displacements"]["B"][2]),0.0)
        self.assertEqual(result["engineering_status"],"REVIEW REQUIRED")

    def test_nodal_point_load_reaction_matches_recovered_member_end_actions(self):
        applied = np.asarray([12500.0, -7500.0, 0.0, 0.0, 0.0, 0.0])
        case = {
            "case_id": "NODAL_POINT_LOAD",
            "type": "NODAL",
            "nodal_loads": {"B": applied.tolist()},
            "element_loads_local": {},
        }
        result = solve_load_case(self.assembly, case, self.restraints)
        reaction = np.asarray(result["support_reactions"]["A"], dtype=float)
        np.testing.assert_allclose(
            reaction[:3], -applied[:3], rtol=1e-10, atol=1e-7
        )
        position = np.asarray([0.0, 0.0, 10.0])
        expected_reaction_moment = -np.cross(position, applied[:3])
        np.testing.assert_allclose(
            reaction[3:], expected_reaction_moment,
            rtol=1e-10, atol=1e-7
        )

        end_local = np.asarray(
            result["member_responses"][0]["end_actions_local_N_Nm"],
            dtype=float,
        )[:6]
        rotation = self.assembly["element_data"][0]["rotation_local_from_global"]
        recovered_global_end_action = np.concatenate((
            rotation.T @ end_local[:3],
            rotation.T @ end_local[3:],
        ))
        np.testing.assert_allclose(
            recovered_global_end_action, reaction,
            rtol=1e-10, atol=1e-7
        )
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

    def test_manual_nodal_actions_are_included_in_generated_load_case_and_equilibrate(self):
        applied = np.asarray([12500.0, -7500.0, 3200.0, 1500.0, -900.0, 600.0])
        case = build_load_case(self.model, self.assembly, {
            "case_id": "MANUAL_NODAL",
            "type": "LIVE",
            "manual_nodal_loads": {"B": applied.tolist()},
        })
        np.testing.assert_allclose(case["nodal_loads"]["B"], applied, atol=1e-10)
        result = solve_load_case(self.assembly, case, self.restraints)
        reaction = np.asarray(result["support_reactions"]["A"], dtype=float)
        np.testing.assert_allclose(reaction[:3], -applied[:3], rtol=1e-10, atol=1e-7)
        expected_moment = -np.cross(np.asarray([0.0, 0.0, 10.0]), applied[:3]) - applied[3:]
        np.testing.assert_allclose(reaction[3:], expected_moment, rtol=1e-10, atol=1e-7)
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

    def test_manual_nodal_actions_reject_unknown_joint_and_invalid_vector(self):
        with self.assertRaisesRegex(ValueError, "unknown joint"):
            build_load_case(self.model, self.assembly, {
                "case_id": "BAD_JOINT", "type": "LIVE",
                "manual_nodal_loads": {"UNKNOWN": [0.0] * 6},
            })
        with self.assertRaisesRegex(ValueError, "six finite components"):
            build_load_case(self.model, self.assembly, {
                "case_id": "BAD_VECTOR", "type": "LIVE",
                "manual_nodal_loads": {"B": [0.0, 1.0]},
            })

    def test_wind_load_generates_transverse_member_action(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"W1","type":"WIND",
            "wind_speed_m_s":35,"direction_global":[1,0,0],"drag_coefficient":1.2})
        self.assertGreater(np.linalg.norm(case["element_loads_local"]["M1"]),0.0)

    def test_wind_direction_is_projected_normal_to_member_axis(self):
        speed = 35.0
        rho = 1.225
        cd = 1.2
        diameter = self.profile["outer_diameter_m"]
        direction = np.asarray([1.0, 0.0, 1.0]) / np.sqrt(2.0)
        case = build_load_case(self.model, self.assembly, {
            "case_id": "W_OBLIQUE", "type": "WIND",
            "air_density_kg_m3": rho, "wind_speed_m_s": speed,
            "drag_coefficient": cd, "direction_global": direction.tolist(),
        })
        local_samples = case["element_distributed_load_local"]["M1"]
        local_q = np.asarray(local_samples[0]["q_local_N_per_m"], dtype=float)
        rotation = self.assembly["element_data"][0]["rotation_local_from_global"]
        recovered_global_q = rotation.T @ local_q
        pressure = 0.5 * rho * speed**2 * cd
        expected_global_q = pressure * diameter * np.asarray([1.0 / np.sqrt(2.0), 0.0, 0.0])
        np.testing.assert_allclose(recovered_global_q, expected_global_q, rtol=1e-12, atol=1e-9)

    def test_wind_parallel_to_member_axis_produces_zero_transverse_load(self):
        case = build_load_case(self.model, self.assembly, {
            "case_id": "W_PARALLEL", "type": "WIND",
            "wind_speed_m_s": 35.0, "direction_global": [0.0, 0.0, 1.0],
            "drag_coefficient": 1.2,
        })
        local_samples = case["element_distributed_load_local"]["M1"]
        for sample in local_samples:
            np.testing.assert_allclose(
                np.asarray(sample["q_local_N_per_m"], dtype=float),
                np.zeros(3), rtol=0.0, atol=1e-12
            )
        np.testing.assert_allclose(
            np.asarray(case["element_loads_local"]["M1"], dtype=float),
            np.zeros(12), rtol=0.0, atol=1e-10
        )

    def test_equivalent_static_seismic_mass_is_lumped_to_nodes(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"E1","type":"SEISMIC",
            "ground_acceleration_m_s2":2.0,"direction_global":[1,0,0]})
        total=sum(np.asarray(v)[0] for v in case["nodal_loads"].values())
        expected=7850*self.assembly["element_data"][0]["section_properties"]["area_m2"]*10*2
        self.assertAlmostEqual(total,expected,places=7)

    def test_morison_steady_current_drag_matches_independent_uniform_load_resultant(self):
        rho = 1025.0
        cd = 1.2
        diameter = self.profile["outer_diameter_m"]
        current = 2.0
        length = 10.0
        expected_q = 0.5 * rho * cd * diameter * abs(current) * current

        case = build_load_case(self.model, self.assembly, {
            "case_id": "MORISON_CURRENT_ONLY",
            "type": "WAVE_MORISON",
            "water_density_kg_m3": rho,
            "Cd": cd,
            "Cm": 2.0,
            "water_depth_m": 10.0,
            "wave_height_m": 0.0,
            "wave_period_s": 8.0,
            "still_water_level_m": 0.0,
            "current_speed_m_s": current,
            "phase_rad": 0.0,
            "direction_global": [1.0, 0.0, 0.0],
        })
        local_samples = case["element_distributed_load_local"]["M1"]
        for sample in (local_samples[0], local_samples[20], local_samples[40], local_samples[-1]):
            np.testing.assert_allclose(
                sample["q_local_N_per_m"], [0.0, expected_q, 0.0],
                rtol=1e-12, atol=1e-10,
            )

        equivalent = np.asarray(case["element_loads_local"]["M1"], dtype=float)
        self.assertAlmostEqual(equivalent[1], expected_q * length / 2.0, places=7)
        self.assertAlmostEqual(equivalent[7], expected_q * length / 2.0, places=7)
        self.assertAlmostEqual(equivalent[5], expected_q * length**2 / 12.0, places=6)
        self.assertAlmostEqual(equivalent[11], -expected_q * length**2 / 12.0, places=6)
        self.assertAlmostEqual(equivalent[1] + equivalent[7], expected_q * length, places=6)

    def test_wave_morison_generates_load_only_on_submerged_member(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"H1","type":"WAVE_MORISON",
            "water_depth_m":10,"wave_height_m":4,"wave_period_s":8,"still_water_level_m":0,
            "water_density_kg_m3":1025,"Cd":1.0,"Cm":2.0,"direction_global":[1,0,0],"phase_rad":0})
        self.assertGreater(np.linalg.norm(case["element_loads_local"]["M1"]),0.0)

    def test_member_response_and_stress_are_recovered(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"D2","type":"DEAD"})
        result=solve_load_case(self.assembly,case,self.restraints)
        stress=member_stress_envelope(self.model,self.assembly,result)
        self.assertEqual(stress[0]["member_id"],"M1")
        self.assertGreaterEqual(stress[0]["stress_MPa"],0.0)

    def test_linear_combination_superposes_responses(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"D3","type":"DEAD"})
        result=solve_load_case(self.assembly,case,self.restraints)
        combo=combine_load_cases([result,result],[1.0,0.5],"D_PLUS_HALF_D")
        np.testing.assert_allclose(combo["joint_displacements"]["B"],
            1.5*np.asarray(result["joint_displacements"]["B"]),rtol=1e-9,atol=1e-12)

    def test_spanwise_recovery_has_expected_station_count_and_distributed_load_variation(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"L1","type":"LIVE","member_load_global_N_per_m":[100.0,0.0,0.0]})
        result=solve_load_case(self.assembly,case,self.restraints)
        diagrams=recover_member_force_diagrams(self.model,self.assembly,result,case,stations=21)
        d=diagrams[0]
        self.assertEqual(len(d["x_m"]),21)
        self.assertGreater(abs(d["Vy_N"][0]-d["Vy_N"][-1]),0.0)
        self.assertAlmostEqual(d["Vy_N"][-1],0.0,places=5)
        self.assertAlmostEqual(d["Mz_Nm"][-1],0.0,places=4)
        self.assertEqual(len(d["max_von_mises_Pa"]),21)

    def test_spanwise_internal_shear_and_bending_match_closed_form_cantilever(self):
        # A prismatic cantilever under constant transverse load has exact
        # V(x)=q(L-x) and M(x)=q(L-x)^2/2 when measured from the fixed end.
        q = 100.0
        length = 10.0
        case = build_load_case(self.model, self.assembly, {
            "case_id": "SPANWISE_CANTILEVER",
            "type": "LIVE",
            "member_load_global_N_per_m": [q, 0.0, 0.0],
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        diagram = recover_member_force_diagrams(
            self.model, self.assembly, result, case, stations=41
        )[0]
        x = np.asarray(diagram["x_m"], dtype=float)
        expected_shear = q * (length - x)
        expected_moment = q * (length - x) ** 2 / 2.0

        self.assertEqual(len(x), 41)
        np.testing.assert_allclose(
            diagram["Vy_N"], expected_shear, rtol=1e-10, atol=1e-7
        )
        np.testing.assert_allclose(
            diagram["Mz_Nm"], expected_moment, rtol=1e-10, atol=1e-6
        )
        np.testing.assert_allclose(diagram["N_N"], np.zeros_like(x), atol=1e-8)
        np.testing.assert_allclose(diagram["Vz_N"], np.zeros_like(x), atol=1e-8)
        np.testing.assert_allclose(diagram["T_Nm"], np.zeros_like(x), atol=1e-8)
        np.testing.assert_allclose(diagram["My_Nm"], np.zeros_like(x), atol=1e-8)
        self.assertAlmostEqual(float(diagram["Vy_N"][0]), q * length, places=7)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][0]), q * length**2 / 2.0, places=6)
        self.assertAlmostEqual(float(diagram["Vy_N"][-1]), 0.0, places=7)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][-1]), 0.0, places=7)
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

    def test_spanwise_recovery_matches_linear_triangular_distributed_load(self):
        # Independent closed-form recovery for q(x)=q_max*x/L in local-y.
        # End actions are prescribed from exact force and first-moment integrals,
        # isolating the spanwise equilibrium recovery from the FEM solver.
        length = 10.0
        q_max = 120.0
        stations = 41
        xs = np.linspace(0.0, length, stations)
        q_samples = np.linspace(0.0, q_max, 81)
        total_shear = q_max * length / 2.0
        fixed_end_moment = q_max * length**2 / 3.0
        response = {
            "member_responses": [{
                "member_id": "M1",
                "end_actions_local_N_Nm": [
                    0.0, -total_shear, 0.0, 0.0, 0.0, -fixed_end_moment,
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                ],
            }],
            "joint_displacements": {"A": [0.0]*6, "B": [0.0]*6},
        }
        load_case = {
            "element_distributed_load_local": {
                "M1": [
                    {"x_over_L": float(i / 80.0),
                     "q_local_N_per_m": [0.0, float(q), 0.0]}
                    for i, q in enumerate(q_samples)
                ]
            }
        }
        diagram = recover_member_force_diagrams(
            self.model, self.assembly, response, load_case, stations=stations
        )[0]
        x = np.asarray(diagram["x_m"], dtype=float)
        expected_shear = q_max * (length**2 - x**2) / (2.0 * length)
        expected_moment = q_max * (
            2.0 * length**3 - 3.0 * x * length**2 + x**3
        ) / (6.0 * length)
        np.testing.assert_allclose(diagram["Vy_N"], expected_shear, rtol=2e-5, atol=1e-5)
        np.testing.assert_allclose(diagram["Mz_Nm"], expected_moment, rtol=2e-5, atol=1e-4)
        self.assertAlmostEqual(float(diagram["Vy_N"][0]), total_shear, places=6)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][0]), fixed_end_moment, places=5)
        self.assertAlmostEqual(float(diagram["Vy_N"][-1]), 0.0, places=6)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][-1]), 0.0, places=5)

    def test_spanwise_piecewise_ramp_plateau_ramp_down_satisfies_cut_equilibrium(self):
        # Piecewise-linear local-y load: ramp 0->80 N/m, plateau,
        # ramp down to zero, then unloaded tail. Knots deliberately do not
        # coincide with the 37 recovery stations.
        length = 10.0
        knot_x = np.asarray([0.0, 2.0, 6.0, 8.0, 10.0])
        knot_q = np.asarray([0.0, 80.0, 80.0, 0.0, 0.0])
        q_samples = [
            {"x_over_L": float(x / length), "q_local_N_per_m": [0.0, float(q), 0.0]}
            for x, q in zip(knot_x, knot_q)
        ]
        # Independent Gauss-Legendre integration of the exact piecewise
        # linear load to obtain the fixed-end resultant and moment.
        gx, gw = np.polynomial.legendre.leggauss(16)

        def integrate_from_cut(cut, moment=False):
            total = 0.0
            for xa, xb in zip(knot_x[:-1], knot_x[1:]):
                lo = max(float(cut), float(xa))
                hi = float(xb)
                if hi <= lo:
                    continue
                points = 0.5 * (hi - lo) * gx + 0.5 * (hi + lo)
                q = np.interp(points, knot_x, knot_q)
                values = q * (points - cut if moment else 1.0)
                total += 0.5 * (hi - lo) * float(np.dot(gw, values))
            return total

        total_shear = integrate_from_cut(0.0)
        fixed_moment = integrate_from_cut(0.0, moment=True)
        response = {
            "member_responses": [{
                "member_id": "M1",
                "end_actions_local_N_Nm": [
                    0.0, -total_shear, 0.0, 0.0, 0.0, -fixed_moment,
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                ],
            }],
            "joint_displacements": {"A": [0.0]*6, "B": [0.0]*6},
        }
        load_case = {"element_distributed_load_local": {"M1": q_samples}}
        diagram = recover_member_force_diagrams(
            self.model, self.assembly, response, load_case, stations=37
        )[0]
        x = np.asarray(diagram["x_m"], dtype=float)
        expected_v = np.asarray([integrate_from_cut(float(cut)) for cut in x])
        expected_m = np.asarray([integrate_from_cut(float(cut), moment=True) for cut in x])

        np.testing.assert_allclose(diagram["Vy_N"], expected_v, rtol=1e-11, atol=1e-8)
        np.testing.assert_allclose(diagram["Mz_Nm"], expected_m, rtol=1e-11, atol=1e-7)
        self.assertAlmostEqual(float(diagram["Vy_N"][0]), total_shear, places=8)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][0]), fixed_moment, places=7)
        self.assertAlmostEqual(float(diagram["Vy_N"][-1]), 0.0, places=8)
        self.assertAlmostEqual(float(diagram["Mz_Nm"][-1]), 0.0, places=8)

        # Local differential/equilibrium checks over every adjacent cut:
        # V(a)-V(b)=integral(q dx), M(a)-M(b)=integral(V dx).
        for i in range(len(x) - 1):
            a, b = float(x[i]), float(x[i + 1])
            self.assertAlmostEqual(
                diagram["Vy_N"][i] - diagram["Vy_N"][i + 1],
                integrate_from_cut(a) - integrate_from_cut(b),
                delta=1e-7,
            )
            self.assertAlmostEqual(
                diagram["Mz_Nm"][i] - diagram["Mz_Nm"][i + 1],
                expected_m[i] - expected_m[i + 1],
                delta=1e-7,
            )

    def test_spanwise_piecewise_load_satisfies_all_local_cut_differential_equations(self):
        # Independent quadrature checks dN/dx=-qx, dVy/dx=-qy,
        # dVz/dx=-qz, dMz/dx=-Vy and dMy/dx=Vz.
        length = 10.0
        knots = np.asarray([0.0, 1.7, 5.8, 7.6, 10.0])
        q_knots = np.asarray([
            [12.0, 0.0, 5.0],
            [12.0, 60.0, 5.0],
            [-8.0, 60.0, -15.0],
            [-8.0, 0.0, -15.0],
            [0.0, 0.0, 0.0],
        ])
        samples = [
            {"x_over_L": float(x / length), "q_local_N_per_m": q.tolist()}
            for x, q in zip(knots, q_knots)
        ]
        gx, gw = np.polynomial.legendre.leggauss(24)

        def integrate_component(cut, component, moment_arm=False):
            total = 0.0
            for xa, xb in zip(knots[:-1], knots[1:]):
                lo, hi = max(float(cut), float(xa)), float(xb)
                if hi <= lo:
                    continue
                points = 0.5 * (hi - lo) * gx + 0.5 * (hi + lo)
                q = np.interp(points, knots, q_knots[:, component])
                if moment_arm:
                    q = q * (points - cut)
                total += 0.5 * (hi - lo) * float(np.dot(gw, q))
            return total

        # End actions establish the exact fixed-end resultants. The test
        # isolates recovery from the FEM solver and checks all five fields.
        resultant = [integrate_component(0.0, j) for j in range(3)]
        first_moment = [integrate_component(0.0, j, True) for j in range(3)]
        response = {
            "member_responses": [{
                "member_id": "M1",
                "end_actions_local_N_Nm": [
                    -resultant[0], -resultant[1], -resultant[2], 0.0,
                    first_moment[2], -first_moment[1],
                    0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                ],
            }],
            "joint_displacements": {"A": [0.0]*6, "B": [0.0]*6},
        }
        load_case = {"element_distributed_load_local": {"M1": samples}}
        diagram = recover_member_force_diagrams(
            self.model, self.assembly, response, load_case, stations=43
        )[0]
        x = np.asarray(diagram["x_m"], dtype=float)
        expected_n = np.asarray([integrate_component(v, 0) for v in x])
        expected_vy = np.asarray([integrate_component(v, 1) for v in x])
        expected_vz = np.asarray([integrate_component(v, 2) for v in x])
        expected_mz = np.asarray([integrate_component(v, 1, True) for v in x])
        expected_my = -np.asarray([integrate_component(v, 2, True) for v in x])
        np.testing.assert_allclose(diagram["N_N"], expected_n, rtol=1e-11, atol=1e-8)
        np.testing.assert_allclose(diagram["Vy_N"], expected_vy, rtol=1e-11, atol=1e-8)
        np.testing.assert_allclose(diagram["Vz_N"], expected_vz, rtol=1e-11, atol=1e-8)
        np.testing.assert_allclose(diagram["Mz_Nm"], expected_mz, rtol=1e-11, atol=1e-7)
        np.testing.assert_allclose(diagram["My_Nm"], expected_my, rtol=1e-11, atol=1e-7)

        # Independently integrate shear over each cut interval to verify
        # the moment change, rather than reusing the expected moment curve.
        def integrate_shear_between(a, b, component):
            points = 0.5 * (b - a) * gx + 0.5 * (b + a)
            shear = np.asarray([integrate_component(v, component) for v in points])
            return 0.5 * (b - a) * float(np.dot(gw, shear))

        for i in range(len(x) - 1):
            a, b = float(x[i]), float(x[i + 1])
            self.assertAlmostEqual(
                diagram["N_N"][i] - diagram["N_N"][i + 1],
                integrate_component(a, 0) - integrate_component(b, 0),
                delta=1e-7,
            )
            self.assertAlmostEqual(
                diagram["Vy_N"][i] - diagram["Vy_N"][i + 1],
                integrate_component(a, 1) - integrate_component(b, 1),
                delta=1e-7,
            )
            self.assertAlmostEqual(
                diagram["Vz_N"][i] - diagram["Vz_N"][i + 1],
                integrate_component(a, 2) - integrate_component(b, 2),
                delta=1e-7,
            )
            self.assertAlmostEqual(
                diagram["Mz_Nm"][i] - diagram["Mz_Nm"][i + 1],
                integrate_shear_between(a, b, 1),
                delta=1e-6,
            )
            self.assertAlmostEqual(
                diagram["My_Nm"][i + 1] - diagram["My_Nm"][i],
                integrate_shear_between(a, b, 2),
                delta=1e-6,
            )

    def test_morison_combined_wave_and_current_matches_independent_vector_quadrature(self):
        # Independently integrate all 12 consistent local end actions for
        # combined Airy-wave velocity, steady current and wave acceleration.
        rho, cd, cm = 1025.0, 1.15, 1.9
        height, period, depth = 2.4, 8.5, 10.0
        current, phase = 0.85, 0.41
        diameter = self.profile["outer_diameter_m"]
        omega = 2.0 * np.pi / period
        k = wave_number(period, depth)
        amplitude = height / 2.0
        points, weights = np.polynomial.legendre.leggauss(192)
        xis = 0.5 * (points + 1.0)
        xis_weights = 0.5 * weights
        R = np.asarray(self.assembly["element_data"][0]["rotation_local_from_global"])
        length = float(self.assembly["element_data"][0]["length_m"])
        expected = np.zeros(12)

        for xi, weight in zip(xis, xis_weights):
            z = -depth + xi * length
            ratio = np.cosh(k * (z + depth)) / np.sinh(k * depth)
            wave_velocity = amplitude * omega * ratio * np.cos(phase)
            total_velocity = wave_velocity + current
            acceleration = amplitude * omega**2 * ratio * np.sin(phase)
            drag = 0.5 * rho * cd * diameter * abs(total_velocity) * total_velocity
            inertia = rho * cm * (np.pi * diameter**2 / 4.0) * acceleration
            q_local = R @ np.asarray([drag + inertia, 0.0, 0.0])

            shape = np.zeros((3, 12))
            shape[0, 0], shape[0, 6] = 1.0 - xi, xi
            shape[1, [1, 5, 7, 11]] = [
                1 - 3*xi**2 + 2*xi**3,
                length*(xi - 2*xi**2 + xi**3),
                3*xi**2 - 2*xi**3,
                length*(-xi**2 + xi**3),
            ]
            shape[2, [2, 4, 8, 10]] = [
                1 - 3*xi**2 + 2*xi**3,
                -length*(xi - 2*xi**2 + xi**3),
                3*xi**2 - 2*xi**3,
                length*(xi**2 - xi**3),
            ]
            expected += shape.T @ q_local * (weight * length)

        case = build_load_case(self.model, self.assembly, {
            "case_id": "WAVE_CURRENT_COMBINED",
            "type": "WAVE_MORISON",
            "water_density_kg_m3": rho,
            "Cd": cd,
            "Cm": cm,
            "water_depth_m": depth,
            "wave_height_m": height,
            "wave_period_s": period,
            "still_water_level_m": 0.0,
            "current_speed_m_s": current,
            "phase_rad": phase,
            "direction_global": [1.0, 0.0, 0.0],
        })
        actual = np.asarray(case["element_loads_local"]["M1"], dtype=float)
        np.testing.assert_allclose(actual, expected, rtol=3e-7, atol=2e-5)

        # Verify the nonlinear combined-velocity drag is not silently treated
        # as the sum of independently calculated wave-only/current-only drag.
        wave_only = 0.5 * rho * cd * diameter * abs(
            amplitude * omega * ratio * np.cos(phase)
        ) * (amplitude * omega * ratio * np.cos(phase))
        combined_drag = 0.5 * rho * cd * diameter * abs(
            amplitude * omega * ratio * np.cos(phase) + current
        ) * (amplitude * omega * ratio * np.cos(phase) + current)
        self.assertNotAlmostEqual(float(combined_drag), float(wave_only), places=4)
        self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")

    def test_spanwise_morison_stress_and_displacement_scaling(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"H2","type":"WAVE_MORISON",
            "water_depth_m":10,"wave_height_m":4,"wave_period_s":8,"still_water_level_m":0,
            "water_density_kg_m3":1025,"Cd":1.0,"Cm":2.0,"direction_global":[1,0,0],"phase_rad":0})
        result=solve_load_case(self.assembly,case,self.restraints)
        diagrams=recover_member_force_diagrams(self.model,self.assembly,result,case)
        self.assertGreater(max(diagrams[0]["max_von_mises_Pa"]),0.0)
        zero=deform_member_coordinates(self.model,result,0.0)
        full=deform_member_coordinates(self.model,result,1.0)
        self.assertEqual(zero["M1"]["start"],full["M1"]["start"])

    def test_report_exporters_generate_three_document_formats(self):
        case=build_load_case(self.model,self.assembly,{"case_id":"D4","type":"DEAD"})
        result=solve_load_case(self.assembly,case,self.restraints)
        diagrams={"D4":recover_member_force_diagrams(self.model,self.assembly,result,case)}
        stress={"D4":diagrams["D4"]}
        self.assertTrue(export_fem_pdf(self.model,[result],diagrams,stress).startswith(b"%PDF"))
        self.assertTrue(export_fem_xlsx(self.model,[result],diagrams,stress).startswith(b"PK"))
        self.assertTrue(export_fem_docx(self.model,[result],diagrams,stress).startswith(b"PK"))

    def test_report_exports_include_recovered_start_and_end_actions(self):
        from io import BytesIO
        from openpyxl import load_workbook
        from docx import Document

        case = build_load_case(self.model, self.assembly, {
            "case_id": "END_ACTIONS", "type": "LIVE",
            "member_load_global_N_per_m": [0.0, 125.0, -40.0],
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        diagrams = {"END_ACTIONS": recover_member_force_diagrams(
            self.model, self.assembly, result, case, stations=21
        )}
        stresses = {"END_ACTIONS": diagrams["END_ACTIONS"]}

        xlsx_bytes = export_fem_xlsx(self.model, [result], diagrams, stresses)
        workbook = load_workbook(BytesIO(xlsx_bytes), data_only=True)
        self.assertIn("End Actions", workbook.sheetnames)
        sheet = workbook["End Actions"]
        self.assertEqual(sheet.max_row, 3)
        self.assertEqual([sheet.cell(2, 3).value, sheet.cell(3, 3).value],
                         ["START", "END"])
        for row_index, station_index in ((2, 0), (3, -1)):
            for column_index, key in enumerate(
                ("N_N", "Vy_N", "Vz_N", "T_Nm", "My_Nm", "Mz_Nm"), start=5
            ):
                self.assertAlmostEqual(
                    sheet.cell(row_index, column_index).value,
                    diagrams["END_ACTIONS"][0][key][station_index],
                    delta=1e-9,
                )

        from pypdf import PdfReader

        pdf_bytes = export_fem_pdf(self.model, [result], diagrams, stresses)
        pdf_text = "\\n".join(
            page.extract_text() or "" for page in PdfReader(BytesIO(pdf_bytes)).pages
        )
        self.assertIn("Recovered member end actions", pdf_text)
        self.assertIn("START", pdf_text)
        self.assertIn("END", pdf_text)
        self.assertIn("Vy (N)", pdf_text)
        self.assertIn("M1", pdf_text)

        docx_bytes = export_fem_docx(self.model, [result], diagrams, stresses)
        document = Document(BytesIO(docx_bytes))
        table_text = " ".join(
            cell.text for table in document.tables
            for row in table.rows for cell in row.cells
        )
        self.assertIn("Recovered member end actions", " ".join(
            paragraph.text for paragraph in document.paragraphs
        ))
        self.assertIn("START", table_text)
        self.assertIn("END", table_text)
        self.assertIn("Vy (N)", table_text)

    def test_stage4_page_syntax_and_canonical_model_source(self):
        page=Path(__file__).parents[1]/"ocean_intella"/"quacking_dolphin"/"pages"/"8_FEM_Load_Cases_And_Structural_Response.py"
        source=page.read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('st.session_state.get("main_structure_model")',source)
        self.assertIn("WAVE_MORISON",source)
        self.assertIn("recover_member_force_diagrams",source)
        self.assertIn("deform_member_coordinates",source)
        self.assertIn("export_fem_pdf",source)
        self.assertIn("von Mises",source)


    def test_cantilever_mesh_refinement_converges_to_independent_uniform_load_solution(self):
        # Compare interpolated displacement at a non-node station so the
        # benchmark measures element interpolation as well as nodal response.
        length = 10.0
        q = 100.0
        station_x = 0.37 * length
        profile = {
            "profile_id": "MESH_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.40, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
        }
        errors = []
        for segment_count in (1, 2, 4, 8):
            joints = [
                {"joint_id": f"N{i}", "x_m": length*i/segment_count, "y_m": 0.0, "z_m": 0.0}
                for i in range(segment_count+1)
            ]
            members = [
                {"member_id": f"E{i}", "start_joint": f"N{i}", "end_joint": f"N{i+1}",
                 "profile_id": "MESH_PIPE", "local_y_reference": "GLOBAL_Y"}
                for i in range(segment_count)
            ]
            model = {"joints": joints, "members": members, "profile_catalog": [profile]}
            assembly = assemble_global_stiffness(model)
            load_case = build_load_case(model, assembly, {
                "case_id": "UNIFORM_Y", "type": "LIVE",
                "member_load_global_N_per_m": [0.0, q, 0.0],
            })
            result = solve_load_case(
                assembly, load_case, {"N0": [True]*6},
            )

            element_index = min(int(station_x / (length/segment_count)), segment_count-1)
            x0 = length*element_index/segment_count
            element_length = length/segment_count
            r = (station_x-x0)/element_length
            n1 = 1.0-3.0*r*r+2.0*r**3
            n2 = element_length*(r-2.0*r*r+r**3)
            n3 = 3.0*r*r-2.0*r**3
            n4 = element_length*(-r*r+r**3)
            start = result["joint_displacements"][f"N{element_index}"]
            end = result["joint_displacements"][f"N{element_index+1}"]
            # Local-y translation maps to global Y; local-z rotation maps to global Z.
            computed = n1*start[1] + n2*start[5] + n3*end[1] + n4*end[5]

            inertia = assembly["element_data"][0]["section_properties"]["Iz_m4"]
            modulus = assembly["element_data"][0]["E_pa"]
            exact = q*station_x**2*(6.0*length**2-4.0*length*station_x+station_x**2)/(24.0*modulus*inertia)
            errors.append(abs(computed-exact)/abs(exact))
            self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

        self.assertTrue(all(errors[i+1] < errors[i] for i in range(len(errors)-1)), errors)
        self.assertLess(errors[-1], 0.002)


    def test_live_load_vector_rejects_nonfinite_values_before_member_iteration(self):
        for vector in ([float("nan"), 0.0, 0.0], [0.0, float("inf"), 0.0]):
            with self.subTest(vector=vector):
                with self.assertRaisesRegex(ValueError, "3 finite values"):
                    build_load_case(self.model, self.assembly, {
                        "case_id": "LIVE_BAD", "type": "LIVE",
                        "member_load_global_N_per_m": vector,
                    })

    def test_dead_and_seismic_loads_reject_invalid_material_density(self):
        for kind in ("DEAD", "SEISMIC"):
            for density in (0.0, float("nan"), float("inf")):
                with self.subTest(kind=kind, density=density):
                    model = {**self.model, "members": [
                        {**self.model["members"][0],
                         "material_properties": {"density_kg_m3": density}}
                    ]}
                    assembly = assemble_global_stiffness(model)
                    case = {"case_id": "DENSITY_BAD", "type": kind,
                            "ground_acceleration_m_s2": 1.0}
                    with self.assertRaisesRegex(ValueError, "density"):
                        build_load_case(model, assembly, case)

    def test_wave_load_rejects_nonfinite_still_water_level(self):
        with self.assertRaisesRegex(ValueError, "still_water_level_m"):
            build_load_case(self.model, self.assembly, {
                "case_id": "WAVE_SWL_BAD", "type": "WAVE_MORISON",
                "water_depth_m": 10.0, "wave_height_m": 2.0,
                "wave_period_s": 8.0, "still_water_level_m": float("nan"),
            })


    def test_global_vertical_load_mapping_satisfies_portal_equilibrium(self):
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "C", "x_m": 4.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "D", "x_m": 4.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {
            "profile_id": "PORTAL_PIPE_Z", "section_shape": "PIPE",
            "outer_diameter_m": 0.30, "wall_thickness_m": 0.015,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        members = [
            {"member_id": "COL_L", "start_joint": "A", "end_joint": "B",
             "profile_id": "PORTAL_PIPE_Z", "local_y_reference": "GLOBAL_X"},
            {"member_id": "BEAM", "start_joint": "B", "end_joint": "C",
             "profile_id": "PORTAL_PIPE_Z", "local_y_reference": "GLOBAL_Z"},
            {"member_id": "COL_R", "start_joint": "D", "end_joint": "C",
             "profile_id": "PORTAL_PIPE_Z", "local_y_reference": "GLOBAL_X"},
        ]
        model = {"joints": joints, "members": members, "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        qz = 75.0
        load_case = build_load_case(model, assembly, {
            "case_id": "PORTAL_LIVE_Z", "type": "LIVE",
            "member_load_global_N_per_m": [0.0, 0.0, qz],
        })
        result = solve_load_case(
            assembly, load_case, {"A": [True]*6, "D": [True]*6},
        )
        # Applied vertical resultant is qz*10 m. Its global-Y moment is
        # -qz times the first moment of member-line x coordinates (4*3 + 4*2).
        applied_force = np.array([0.0, 0.0, qz*10.0])
        applied_moment = np.array([0.0, -qz*(4.0*3.0 + 4.0*2.0), 0.0])
        coordinates = {j["joint_id"]: np.array([j["x_m"], j["y_m"], j["z_m"]]) for j in joints}
        reaction_force = np.zeros(3)
        reaction_moment = np.zeros(3)
        for joint_id, values in result["support_reactions"].items():
            action = np.asarray(values, dtype=float)
            reaction_force += action[:3]
            reaction_moment += action[3:] + np.cross(coordinates[joint_id], action[:3])
        np.testing.assert_allclose(reaction_force + applied_force, np.zeros(3), rtol=1e-9, atol=1e-5)
        np.testing.assert_allclose(reaction_moment + applied_moment, np.zeros(3), rtol=1e-9, atol=1e-4)
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)


    def test_dead_self_weight_resultant_and_support_equilibrium_match_independent_reference(self):
        density = 7850.0
        area = self.assembly["element_data"][0]["section_properties"]["area_m2"]
        length = 10.0
        gravity = 9.80665
        expected_weight = density * area * gravity * length
        case = build_load_case(self.model, self.assembly, {
            "case_id": "DEAD_INDEPENDENT", "type": "DEAD",
        })
        result = solve_load_case(self.assembly, case, self.restraints)

        # The member is vertical and lies on the global Z axis. Its self-weight
        # resultant is therefore -W in Z, with zero moment about the support.
        reaction = np.asarray(result["support_reactions"]["A"], dtype=float)
        self.assertAlmostEqual(reaction[2], expected_weight, places=6)
        self.assertAlmostEqual(reaction[3], 0.0, places=6)
        self.assertAlmostEqual(reaction[4], 0.0, places=6)
        self.assertAlmostEqual(reaction[5], 0.0, places=6)
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)

        # Independently integrate the constant gravity line load in global Z.
        expected_line_load = -density * area * gravity
        self.assertAlmostEqual(expected_line_load * length, -expected_weight, places=7)

    def test_seismic_lumped_mass_matches_independent_force_and_first_moment(self):
        density = 7850.0
        area = self.assembly["element_data"][0]["section_properties"]["area_m2"]
        length = 10.0
        acceleration = 2.0
        total_mass = density * area * length
        expected_force = total_mass * acceleration

        case = build_load_case(self.model, self.assembly, {
            "case_id": "SEISMIC_INDEPENDENT", "type": "SEISMIC",
            "ground_acceleration_m_s2": acceleration,
            "direction_global": [1.0, 0.0, 0.0],
        })
        nodal_a = np.asarray(case["nodal_loads"]["A"], dtype=float)
        nodal_b = np.asarray(case["nodal_loads"]["B"], dtype=float)
        np.testing.assert_allclose(nodal_a[:3], [expected_force / 2.0, 0.0, 0.0],
                                   rtol=1e-12, atol=1e-9)
        np.testing.assert_allclose(nodal_b[:3], [expected_force / 2.0, 0.0, 0.0],
                                   rtol=1e-12, atol=1e-9)
        self.assertAlmostEqual(nodal_a[0] + nodal_b[0], expected_force, places=7)

        result = solve_load_case(self.assembly, case, self.restraints)
        reaction = np.asarray(result["support_reactions"]["A"], dtype=float)
        # Take moments about the restrained support A at z=-10 m.
        # The equivalent nodal forces act at A and B, so their resultant
        # has a +5 m lever arm from A and produces +5*F about global Y.
        expected_applied_moment_y_about_support = 0.5 * length * expected_force
        self.assertAlmostEqual(reaction[0], -expected_force, places=6)
        self.assertAlmostEqual(
            reaction[4], -expected_applied_moment_y_about_support, places=6
        )
        self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)



    def test_wave_only_morison_resultant_matches_independent_airy_quadrature(self):
        # Independent numerical integration of linear Airy kinematics and
        # Morison drag + inertia along the fully submerged vertical member.
        rho = 1025.0
        cd = 1.2
        cm = 2.0
        height = 2.0
        period = 8.0
        depth = 10.0
        phase = 0.37
        diameter = self.profile["outer_diameter_m"]
        omega = 2.0 * np.pi / period
        k = wave_number(period, depth)
        amplitude = height / 2.0

        case = build_load_case(self.model, self.assembly, {
            "case_id": "WAVE_AIRY_INDEPENDENT",
            "type": "WAVE_MORISON",
            "water_density_kg_m3": rho,
            "Cd": cd,
            "Cm": cm,
            "water_depth_m": depth,
            "wave_height_m": height,
            "wave_period_s": period,
            "still_water_level_m": 0.0,
            "current_speed_m_s": 0.0,
            "phase_rad": phase,
            "direction_global": [1.0, 0.0, 0.0],
        })

        # High-order Gauss-Legendre quadrature is independent of the
        # production four-point consistent-load integration.
        points, weights = np.polynomial.legendre.leggauss(160)
        z = 0.5 * depth * (points + 1.0) - depth
        dz_weights = 0.5 * depth * weights
        z_relative = z + depth
        ratio = np.cosh(k * z_relative) / np.sinh(k * depth)
        velocity = amplitude * omega * ratio * np.cos(phase)
        acceleration = amplitude * omega**2 * ratio * np.sin(phase)
        drag = 0.5 * rho * cd * diameter * np.abs(velocity) * velocity
        inertia = rho * cm * (np.pi * diameter**2 / 4.0) * acceleration
        expected_resultant = float(np.sum((drag + inertia) * dz_weights))

        equivalent = np.asarray(case["element_loads_local"]["M1"], dtype=float)
        actual_resultant = equivalent[1] + equivalent[7]
        self.assertGreater(expected_resultant, 0.0)
        self.assertAlmostEqual(actual_resultant, expected_resultant, delta=2e-4 * expected_resultant)
        self.assertLess(np.linalg.norm(equivalent[[0, 2, 3, 4, 6, 8, 9, 10]]), 1e-7)


    def test_morison_partial_submergence_matches_independent_quadrature(self):
        # The member crosses the still-water level. Independent integration
        # covers only the submerged segment, with the free-surface cut at z=0.
        model = {**self.model, "joints": [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": -10.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 2.0},
        ]}
        assembly = assemble_global_stiffness(model)
        rho, cd, cm = 1025.0, 1.15, 1.9
        height, period, depth = 2.4, 8.5, 10.0
        current, phase = 0.85, 0.41
        diameter = self.profile["outer_diameter_m"]
        omega = 2.0 * np.pi / period
        k = wave_number(period, depth)
        amplitude = height / 2.0
        length = 12.0
        submerged_end = 10.0 / 12.0
        points, weights = np.polynomial.legendre.leggauss(192)
        xis = 0.5 * submerged_end * (points + 1.0)
        xis_weights = 0.5 * submerged_end * weights
        R = np.asarray(assembly["element_data"][0]["rotation_local_from_global"])
        expected = np.zeros(12)

        for xi, weight in zip(xis, xis_weights):
            z = -10.0 + xi * length
            ratio = np.cosh(k * (z + depth)) / np.sinh(k * depth)
            wave_velocity = amplitude * omega * ratio * np.cos(phase)
            total_velocity = wave_velocity + current
            acceleration = amplitude * omega**2 * ratio * np.sin(phase)
            drag = 0.5 * rho * cd * diameter * abs(total_velocity) * total_velocity
            inertia = rho * cm * (np.pi * diameter**2 / 4.0) * acceleration
            q_local = R @ np.asarray([drag + inertia, 0.0, 0.0])

            shape = np.zeros((3, 12))
            shape[0, 0], shape[0, 6] = 1.0 - xi, xi
            shape[1, [1, 5, 7, 11]] = [
                1 - 3*xi**2 + 2*xi**3,
                length*(xi - 2*xi**2 + xi**3),
                3*xi**2 - 2*xi**3,
                length*(-xi**2 + xi**3),
            ]
            shape[2, [2, 4, 8, 10]] = [
                1 - 3*xi**2 + 2*xi**3,
                -length*(xi - 2*xi**2 + xi**3),
                3*xi**2 - 2*xi**3,
                length*(xi**2 - xi**3),
            ]
            expected += shape.T @ q_local * (weight * length)

        case = build_load_case(model, assembly, {
            "case_id": "WAVE_PARTIAL_SUBMERGENCE",
            "type": "WAVE_MORISON",
            "water_density_kg_m3": rho, "Cd": cd, "Cm": cm,
            "water_depth_m": depth, "wave_height_m": height,
            "wave_period_s": period, "still_water_level_m": 0.0,
            "current_speed_m_s": current, "phase_rad": phase,
            "direction_global": [1.0, 0.0, 0.0],
        })
        # Isolate Morison sampling from consistent-load integration: the
        # midpoint is submerged and the 0.9L sample is above still water.
        samples = case["element_distributed_load_local"]["M1"]
        for sample in samples:
            xi = float(sample["x_over_L"])
            z = -10.0 + xi * length
            if z > 0.0 or z < -depth:
                expected_q = np.zeros(3)
            else:
                ratio_sample = np.cosh(k * (z + depth)) / np.sinh(k * depth)
                velocity_sample = amplitude * omega * ratio_sample * np.cos(phase) + current
                acceleration_sample = amplitude * omega**2 * ratio_sample * np.sin(phase)
                force_sample = (
                    0.5 * rho * cd * diameter * abs(velocity_sample) * velocity_sample
                    + rho * cm * (np.pi * diameter**2 / 4.0) * acceleration_sample
                )
                expected_q = R @ np.asarray([force_sample, 0.0, 0.0])
            np.testing.assert_allclose(
                sample["q_local_N_per_m"], expected_q, rtol=3e-12, atol=2e-10,
                err_msg=f"Morison distributed sample mismatch at x/L={xi}",
            )

        actual = np.asarray(case["element_loads_local"]["M1"], dtype=float)
        np.testing.assert_allclose(actual, expected, rtol=3e-7, atol=2e-5)
        self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")


    def test_morison_inclined_member_crossing_seabed_and_swl_matches_independent_global_wrench(self):
        # An inclined member crosses both the seabed and SWL. Validate the
        # complete equivalent-load wrench against independent high-order
        # integration in global coordinates, not just a vertical resultant.
        model = {**self.model, "joints": [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": -12.0},
            {"joint_id": "B", "x_m": 6.0, "y_m": 0.0, "z_m": 2.0},
        ]}
        assembly = assemble_global_stiffness(model)
        params = {
            "case_id": "WAVE_INCLINED_CROSSING_BOTH",
            "type": "WAVE_MORISON", "water_density_kg_m3": 1025.0,
            "Cd": 1.1, "Cm": 1.8, "water_depth_m": 10.0,
            "wave_height_m": 2.2, "wave_period_s": 8.2,
            "still_water_level_m": 0.0, "current_speed_m_s": 0.55,
            "phase_rad": 0.32, "direction_global": [0.0, 1.0, 0.0],
        }
        case = build_load_case(model, assembly, params)
        fe = np.asarray(case["element_loads_local"]["M1"], dtype=float)
        element = assembly["element_data"][0]
        R = np.asarray(element["rotation_local_from_global"], dtype=float)
        p0 = np.array([0.0, 0.0, -12.0])
        delta = np.array([6.0, 0.0, 14.0])
        length = float(element["length_m"])
        rho, cd, cm = params["water_density_kg_m3"], params["Cd"], params["Cm"]
        depth, H, period = params["water_depth_m"], params["wave_height_m"], params["wave_period_s"]
        omega = 2.0*np.pi/period
        k = wave_number(period, depth)
        amp = H/2.0
        axis = delta/length
        direction = np.asarray(params["direction_global"], dtype=float)
        transverse = direction - np.dot(direction, axis)*axis
        # Wet interval: z in [-10, 0], parameterized along the inclined member.
        left, right = 2.0/14.0, 12.0/14.0
        points, weights = np.polynomial.legendre.leggauss(192)
        xis = left + (right-left)*0.5*(points+1.0)
        dxis = (right-left)*0.5*weights
        expected_force = np.zeros(3)
        expected_moment = np.zeros(3)
        for xi, weight in zip(xis, dxis):
            point = p0 + xi*delta
            zrel = point[2] + depth
            ratio = np.cosh(k*zrel)/np.sinh(k*depth)
            velocity = amp*omega*ratio*np.cos(params["phase_rad"]) + params["current_speed_m_s"]
            acceleration = amp*omega**2*ratio*np.sin(params["phase_rad"])
            drag = 0.5*rho*cd*self.profile["outer_diameter_m"]*abs(velocity)*velocity
            inertia = rho*cm*(np.pi*self.profile["outer_diameter_m"]**2/4.0)*acceleration
            q = (drag+inertia)*transverse
            dF = q*(weight*length)
            expected_force += dF
            expected_moment += np.cross(point, dF)
        actual_force = R.T @ (fe[:3] + fe[6:9])
        actual_moment = (
            np.cross(p0, R.T@fe[:3]) + R.T@fe[3:6]
            + np.cross(p0+delta, R.T@fe[6:9]) + R.T@fe[9:12]
        )
        np.testing.assert_allclose(actual_force, expected_force, rtol=4e-7, atol=2e-5)
        np.testing.assert_allclose(actual_moment, expected_moment, rtol=8e-7, atol=3e-4)
        self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")

    def test_morison_horizontal_member_fully_submerged_and_fully_dry_limits(self):
        # A straight horizontal centerline cannot be partly submerged by a
        # horizontal SWL plane; test its fully wet and fully dry limiting cases.
        for z, submerged in ((-5.0, True), (1.0, False)):
            with self.subTest(z=z):
                model = {**self.model, "joints": [
                    {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": z},
                    {"joint_id": "B", "x_m": 10.0, "y_m": 0.0, "z_m": z},
                ], "members": [{**self.model["members"][0], "local_y_reference": "GLOBAL_Z"}]}
                assembly = assemble_global_stiffness(model)
                case = build_load_case(model, assembly, {
                    "case_id": f"WAVE_HORIZONTAL_{z}", "type": "WAVE_MORISON",
                    "water_density_kg_m3": 1025.0, "Cd": 1.0, "Cm": 2.0,
                    "water_depth_m": 10.0, "wave_height_m": 2.0,
                    "wave_period_s": 8.0, "still_water_level_m": 0.0,
                    "current_speed_m_s": 0.4, "phase_rad": 0.3,
                    "direction_global": [0.0, 1.0, 0.0],
                })
                samples = case["element_distributed_load_local"]["M1"]
                if submerged:
                    self.assertTrue(any(np.linalg.norm(s["q_local_N_per_m"]) > 0 for s in samples))
                    self.assertGreater(np.linalg.norm(case["element_loads_local"]["M1"]), 0.0)
                else:
                    for sample in samples:
                        np.testing.assert_array_equal(sample["q_local_N_per_m"], np.zeros(3))
                    np.testing.assert_allclose(case["element_loads_local"]["M1"], np.zeros(12), atol=1e-12)
                self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")


    def test_morison_fully_above_swl_and_fully_below_seabed_have_zero_load(self):
        # The two dry-domain limits must remain exactly unloaded, including
        # the consistent nodal force and moment vector.
        for z in (1.0, -11.0):
            with self.subTest(centerline_elevation_m=z):
                model = {**self.model, "joints": [
                    {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": z},
                    {"joint_id": "B", "x_m": 10.0, "y_m": 0.0, "z_m": z},
                ], "members": [{**self.model["members"][0], "local_y_reference": "GLOBAL_Z"}]}
                assembly = assemble_global_stiffness(model)
                case = build_load_case(model, assembly, {
                    "case_id": f"WAVE_DRY_LIMIT_{z}", "type": "WAVE_MORISON",
                    "water_density_kg_m3": 1025.0, "Cd": 1.0, "Cm": 2.0,
                    "water_depth_m": 10.0, "wave_height_m": 2.0,
                    "wave_period_s": 8.0, "still_water_level_m": 0.0,
                    "current_speed_m_s": 0.4, "phase_rad": 0.3,
                    "direction_global": [0.0, 1.0, 0.0],
                })
                for sample in case["element_distributed_load_local"]["M1"]:
                    np.testing.assert_array_equal(sample["q_local_N_per_m"], np.zeros(3))
                np.testing.assert_allclose(case["element_loads_local"]["M1"], np.zeros(12), atol=1e-12)

    def test_morison_partial_submergence_parameter_sweep_matches_independent_wrench_quadrature(self):
        # Sweep wave period/height, current, diameter, depth and inclination.
        # Every member crosses both seabed and SWL, so the independent
        # high-order reference integrates only the analytically defined wet
        # interval and compares the complete global force + moment wrench.
        scenarios = [
            {"depth": 8.0, "height": 1.2, "period": 6.5, "current": 0.2, "diameter": 0.30, "dx": 3.0},
            {"depth": 10.0, "height": 2.4, "period": 8.5, "current": 0.85, "diameter": 0.40, "dx": 6.0},
            {"depth": 14.0, "height": 3.0, "period": 11.0, "current": -0.35, "diameter": 0.55, "dx": 9.0},
        ]
        points, weights = np.polynomial.legendre.leggauss(256)
        for index, item in enumerate(scenarios):
            with self.subTest(scenario=index):
                depth, height, period = item["depth"], item["height"], item["period"]
                p0 = np.array([0.0, 0.0, -depth-2.0])
                delta = np.array([item["dx"], 0.0, depth+4.0])
                p1 = p0 + delta
                profile = {**self.profile, "outer_diameter_m": item["diameter"],
                           "wall_thickness_m": min(0.02, item["diameter"]/20.0)}
                model = {**self.model, "joints": [
                    {"joint_id": "A", "x_m": float(p0[0]), "y_m": float(p0[1]), "z_m": float(p0[2])},
                    {"joint_id": "B", "x_m": float(p1[0]), "y_m": float(p1[1]), "z_m": float(p1[2])},
                ], "profile_catalog": [profile]}
                assembly = assemble_global_stiffness(model)
                params = {
                    "case_id": f"WAVE_SWEEP_{index}", "type": "WAVE_MORISON",
                    "water_density_kg_m3": 1025.0, "Cd": 1.1, "Cm": 1.8,
                    "water_depth_m": depth, "wave_height_m": height,
                    "wave_period_s": period, "still_water_level_m": 0.0,
                    "current_speed_m_s": item["current"], "phase_rad": 0.37,
                    "direction_global": [0.0, 1.0, 0.0],
                }
                case = build_load_case(model, assembly, params)
                # Recovery samples must resolve each wet/dry jump with
                # one-sided points rather than interpolating across a long span.
                sample_rows = case["element_distributed_load_local"]["M1"]
                sample_x = np.asarray([row["x_over_L"] for row in sample_rows])
                for level in (-depth, 0.0):
                    crossing = (level - p0[2]) / delta[2]
                    for expected_x in (crossing - 1e-9, crossing, crossing + 1e-9):
                        self.assertTrue(np.any(np.isclose(sample_x, expected_x, rtol=0.0, atol=2e-15)))
                    left_row = sample_rows[int(np.argmin(np.abs(sample_x - (crossing - 1e-9))))]
                    right_row = sample_rows[int(np.argmin(np.abs(sample_x - (crossing + 1e-9))))]
                    if level == -depth:
                        self.assertEqual(np.linalg.norm(left_row["q_local_N_per_m"]), 0.0)
                        self.assertGreater(np.linalg.norm(right_row["q_local_N_per_m"]), 0.0)
                    else:
                        self.assertGreater(np.linalg.norm(left_row["q_local_N_per_m"]), 0.0)
                        self.assertEqual(np.linalg.norm(right_row["q_local_N_per_m"]), 0.0)
                element = assembly["element_data"][0]
                R = np.asarray(element["rotation_local_from_global"], dtype=float)
                length = float(element["length_m"])
                axis = delta/length
                direction = np.asarray(params["direction_global"], dtype=float)
                transverse = direction - np.dot(direction, axis)*axis
                left = ( -depth - p0[2] ) / delta[2]
                right = ( 0.0 - p0[2] ) / delta[2]
                xis = left + (right-left)*0.5*(points+1.0)
                dxis = (right-left)*0.5*weights
                omega = 2.0*np.pi/period
                wave_number_value = wave_number(period, depth)
                amplitude = height/2.0
                expected_force = np.zeros(3)
                expected_moment = np.zeros(3)
                for xi, weight in zip(xis, dxis):
                    point = p0 + xi*delta
                    ratio = np.cosh(wave_number_value*(point[2]+depth))/np.sinh(wave_number_value*depth)
                    velocity = amplitude*omega*ratio*np.cos(params["phase_rad"]) + item["current"]
                    acceleration = amplitude*omega**2*ratio*np.sin(params["phase_rad"])
                    drag = 0.5*1025.0*1.1*item["diameter"]*abs(velocity)*velocity
                    inertia = 1025.0*1.8*(np.pi*item["diameter"]**2/4.0)*acceleration
                    dforce = (drag+inertia)*transverse*(weight*length)
                    expected_force += dforce
                    expected_moment += np.cross(point, dforce)
                fe = np.asarray(case["element_loads_local"]["M1"], dtype=float)
                actual_force = R.T @ (fe[:3]+fe[6:9])
                actual_moment = (
                    np.cross(p0, R.T@fe[:3]) + R.T@fe[3:6]
                    + np.cross(p1, R.T@fe[6:9]) + R.T@fe[9:12]
                )
                np.testing.assert_allclose(actual_force, expected_force, rtol=5e-7, atol=3e-5)
                np.testing.assert_allclose(actual_moment, expected_moment, rtol=1e-6, atol=5e-4)
                self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")


    def test_morison_recovery_sample_density_converges_against_continuous_global_wrench(self):
        depth, height, period = 10.0, 2.4, 8.5
        p0 = np.array([0.0, 0.0, -depth-2.0])
        delta = np.array([6.0, 0.0, depth+4.0])
        p1 = p0 + delta
        profile = {**self.profile, "outer_diameter_m": 0.4}
        model = {**self.model, "joints": [
            {"joint_id": "A", "x_m": float(p0[0]), "y_m": float(p0[1]), "z_m": float(p0[2])},
            {"joint_id": "B", "x_m": float(p1[0]), "y_m": float(p1[1]), "z_m": float(p1[2])},
        ], "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        rho, cd, cm, current, phase = 1025.0, 1.1, 1.8, 0.55, 0.37
        params = {
            "case_id": "MORISON_SAMPLE_CONVERGENCE", "type": "WAVE_MORISON",
            "water_density_kg_m3": rho, "Cd": cd, "Cm": cm,
            "water_depth_m": depth, "wave_height_m": height,
            "wave_period_s": period, "still_water_level_m": 0.0,
            "current_speed_m_s": current, "phase_rad": phase,
            "direction_global": [0.0, 1.0, 0.0],
        }
        element = assembly["element_data"][0]
        rotation = np.asarray(element["rotation_local_from_global"], dtype=float)
        length = float(element["length_m"])
        axis = delta/length
        direction = np.asarray(params["direction_global"], dtype=float)
        direction /= np.linalg.norm(direction)
        transverse = direction - np.dot(direction, axis)*axis
        omega = 2.0*np.pi/period
        k = wave_number(period, depth)
        diameter = profile["outer_diameter_m"]
        amp = height/2.0

        def q_global(r):
            point = p0 + float(r)*delta
            relative = float(point[2])
            if relative > 0.0 or relative < -depth:
                return np.zeros(3)
            zrel = relative + depth
            ratio = np.cosh(min(k*zrel,350.0))/np.sinh(min(k*depth,350.0))
            velocity = amp*omega*ratio*np.cos(phase)+current
            acceleration = amp*omega**2*ratio*np.sin(phase)
            drag = 0.5*rho*cd*diameter*abs(velocity)*velocity
            inertia = rho*cm*(np.pi*diameter**2/4.0)*acceleration
            return (drag+inertia)*transverse

        # High-order reference, split exactly at the wet/dry crossings.
        seabed_crossing = 2.0/(depth+4.0)
        swl_crossing = (depth+2.0)/(depth+4.0)
        gauss_x, gauss_w = np.polynomial.legendre.leggauss(128)
        ref_force = np.zeros(3)
        ref_moment = np.zeros(3)
        for left,right in ((seabed_crossing,swl_crossing),):
            rs = 0.5*(right-left)*gauss_x + 0.5*(right+left)
            ws = 0.5*(right-left)*gauss_w
            for r,w in zip(rs,ws):
                q = q_global(float(r))
                position = p0 + float(r)*delta
                ref_force += q*(w*length)
                ref_moment += np.cross(position,q)*(w*length)
        reference = np.concatenate((ref_force,ref_moment/length))
        errors = {}
        for count in (81,161,321,641):
            case = build_load_case(model, assembly, {**params,"recovery_sample_count":count})
            rows = case["element_distributed_load_local"]["M1"]
            self.assertEqual(len(rows), count + 6)  # two crossings, each with one-sided samples
            rs = np.asarray([row["x_over_L"] for row in rows],dtype=float)
            qs = np.asarray([row["q_local_N_per_m"] for row in rows],dtype=float)
            qg = (rotation.T @ qs.T).T
            force = np.zeros(3)
            moment = np.zeros(3)
            for i in range(len(rs)-1):
                dr=rs[i+1]-rs[i]
                qa,qb=qg[i],qg[i+1]
                ra,rb=rs[i],rs[i+1]
                force += 0.5*(qa+qb)*(dr*length)
                pa,pb=p0+ra*delta,p0+rb*delta
                moment += 0.5*(np.cross(pa,qa)+np.cross(pb,qb))*(dr*length)
            estimate=np.concatenate((force,moment/length))
            errors[count]=float(np.linalg.norm(estimate-reference)/max(1.0,np.linalg.norm(reference)))
            self.assertEqual(case["engineering_status"],"REVIEW REQUIRED")
        self.assertLess(errors[641],errors[81])
        self.assertLess(errors[321],errors[81])
        self.assertEqual(sorted(errors),[81,161,321,641])

    def test_morison_recovery_sample_count_rejects_invalid_values(self):
        for value in (True, 80, 4098, 161.0, "321"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError,"recovery_sample_count"):
                    build_load_case(self.model,self.assembly,{
                        "case_id":"BAD_RECOVERY_SAMPLES","type":"WAVE_MORISON",
                        "water_depth_m":10.0,"wave_height_m":2.0,"wave_period_s":8.0,
                        "recovery_sample_count":value,
                    })

    def test_morison_recovery_sampling_converges_for_inclined_member_end_actions(self):
        # The solver load vector is integrated from the continuous Morison
        # callback. The recovered diagram uses the exported sampled load field;
        # increasing its sample density should converge the recovered far-end
        # section actions toward a high-resolution sampled reference.
        depth, height, period = 10.0, 2.4, 8.5
        p0 = np.array([0.0, 0.0, -depth-2.0])
        delta = np.array([6.0, 0.0, depth+4.0])
        p1 = p0 + delta
        profile = {**self.profile, "outer_diameter_m": 0.4}
        model = {**self.model, "joints": [
            {"joint_id": "A", "x_m": float(p0[0]), "y_m": float(p0[1]), "z_m": float(p0[2])},
            {"joint_id": "B", "x_m": float(p1[0]), "y_m": float(p1[1]), "z_m": float(p1[2])},
        ], "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        params = {
            "case_id": "WAVE_RECOVERY_CONVERGENCE", "type": "WAVE_MORISON",
            "water_density_kg_m3": 1025.0, "Cd": 1.1, "Cm": 1.8,
            "water_depth_m": depth, "wave_height_m": height,
            "wave_period_s": period, "still_water_level_m": 0.0,
            "current_speed_m_s": 0.55, "phase_rad": 0.37,
            "direction_global": [0.0, 1.0, 0.0],
        }

        recovered = {}
        solver_end = None
        for sample_count in (81, 161, 321, 641, 4097):
            case = build_load_case(
                model, assembly,
                {**params, "recovery_sample_count": sample_count},
            )
            result = solve_load_case(assembly, case, {"A": [True] * 6})
            if solver_end is None:
                solver_end = np.asarray(
                    result["member_responses"][0]["end_actions_local_N_Nm"],
                    dtype=float,
                ).reshape(2, 6)[1]
            diagram = recover_member_force_diagrams(
                model, assembly, result, case, stations=101
            )[0]
            recovered[sample_count] = np.asarray([
                diagram["N_N"][-1], diagram["Vy_N"][-1],
                diagram["Vz_N"][-1], diagram["T_Nm"][-1],
                diagram["My_Nm"][-1], diagram["Mz_Nm"][-1],
            ], dtype=float)

        reference = recovered[4097]
        errors = {
            count: float(
                np.linalg.norm(values-reference)
                / max(1.0, np.linalg.norm(reference))
            )
            for count, values in recovered.items() if count != 4097
        }
        self.assertTrue(all(np.all(np.isfinite(v)) for v in recovered.values()))
        self.assertLess(errors[161], errors[81])
        self.assertLess(errors[321], errors[161])
        self.assertLess(errors[641], errors[321])
        # The highest-resolution recovered result must also close closely to
        # the independently integrated solver end action vector.
        np.testing.assert_allclose(
            reference, solver_end, rtol=2e-7, atol=0.1,
            err_msg="High-resolution Morison recovery does not close to solver end actions.",
        )

    def test_morison_inclined_member_cut_section_equilibrium_at_seabed_and_swl(self):
        # Exercise stations aligned with and deliberately offset from both
        # wet/dry crossings. References integrate the sampled piecewise-linear
        # load field consumed by recovery, not the continuous Morison formula.
        depth, height, period = 10.0, 2.4, 8.5
        p0 = np.array([0.0, 0.0, -depth-2.0])
        delta = np.array([6.0, 0.0, depth+4.0])
        p1 = p0 + delta
        profile = {**self.profile, "outer_diameter_m": 0.4}
        model = {**self.model, "joints": [
            {"joint_id": "A", "x_m": float(p0[0]), "y_m": float(p0[1]), "z_m": float(p0[2])},
            {"joint_id": "B", "x_m": float(p1[0]), "y_m": float(p1[1]), "z_m": float(p1[2])},
        ], "profile_catalog": [profile]}
        assembly = assemble_global_stiffness(model)
        params = {
            "case_id": "WAVE_CUT_EQUILIBRIUM", "type": "WAVE_MORISON",
            "water_density_kg_m3": 1025.0, "Cd": 1.1, "Cm": 1.8,
            "water_depth_m": depth, "wave_height_m": height,
            "wave_period_s": period, "still_water_level_m": 0.0,
            "current_speed_m_s": 0.55, "phase_rad": 0.37,
            "direction_global": [0.0, 1.0, 0.0],
        }
        case = build_load_case(model, assembly, params)
        result = solve_load_case(assembly, case, {"A": [True]*6})
        element = assembly["element_data"][0]
        length = float(element["length_m"])
        seabed_crossing = 2.0 / (depth + 4.0)
        swl_crossing = (depth + 2.0) / (depth + 4.0)
        crossings = (seabed_crossing, swl_crossing)
        sample_rows = case["element_distributed_load_local"]["M1"]
        sample_x = np.asarray([row["x_over_L"] for row in sample_rows], dtype=float)
        sample_q = np.asarray([row["q_local_N_per_m"] for row in sample_rows], dtype=float)

        def q_local(xi):
            return np.asarray([
                np.interp(xi, sample_x, sample_q[:, component])
                for component in range(3)
            ])

        points, weights = np.polynomial.legendre.leggauss(16)
        end = np.asarray(result["member_responses"][0]["end_actions_local_N_Nm"], dtype=float).reshape(2, 6)
        N0, Vy0, Vz0 = -end[0, 0], -end[0, 1], -end[0, 2]
        My0, Mz0 = -end[0, 4], -end[0, 5]

        # 29 stations align with the crossings; 37 and 53 stations do not.
        for station_count in (29, 37, 53):
            with self.subTest(stations=station_count):
                diagram = recover_member_force_diagrams(
                    model, assembly, result, case, stations=station_count
                )[0]
                station_x = np.asarray(diagram["x_m"], dtype=float)
                for crossing in crossings:
                    insertion = int(np.searchsorted(station_x / length, crossing))
                    station_indices = sorted({
                        max(0, min(station_count-1, insertion+offset))
                        for offset in (-1, 0, 1)
                    })
                    for station_index in station_indices:
                        x = float(station_x[station_index])
                        cut = x/length
                        force_int = np.zeros(3)
                        first_moment_int = np.zeros(3)
                        cuts = [v for v in sample_x if v < cut] + [cut]
                        for left, right in zip(cuts[:-1], cuts[1:]):
                            if right-left <= 1e-15:
                                continue
                            xis = left + (right-left)*0.5*(points+1.0)
                            dxis = (right-left)*0.5*weights
                            for xi, wi in zip(xis, dxis):
                                q = q_local(float(xi))
                                force_int += q*(wi*length)
                                first_moment_int += q*((x-float(xi)*length)*wi*length)
                        expected = {
                            "N_N": N0-force_int[0],
                            "Vy_N": Vy0-force_int[1],
                            "Vz_N": Vz0-force_int[2],
                            "Mz_Nm": Mz0-Vy0*x+first_moment_int[1],
                            "My_Nm": My0+Vz0*x-first_moment_int[2],
                        }
                        for key, value in expected.items():
                            np.testing.assert_allclose(
                                diagram[key][station_index], value,
                                rtol=2e-7, atol=2e-5,
                                err_msg=(
                                    f"{key} mismatch at stations={station_count}, "
                                    f"x/L={cut:.12g}, crossing={crossing:.12g}"
                                ),
                            )
        # The far-end recovered section resultants must close against the
        # solver's far-end element actions, including across wet/dry load jumps.
        recovered_far_end = np.asarray([
            diagram["N_N"][-1], diagram["Vy_N"][-1],
            diagram["Vz_N"][-1], diagram["T_Nm"][-1],
            diagram["My_Nm"][-1], diagram["Mz_Nm"][-1],
        ], dtype=float)
        # The solver's consistent element vector is integrated from the
        # continuous Morison callback, while force recovery integrates the
        # exported piecewise-linear sample field (321 base samples plus
        # one-sided wet/dry knots). Keep a tight absolute closure bound in
        # engineering units without demanding bit-level identity between
        # these two independently evaluated load representations.
        np.testing.assert_allclose(
            recovered_far_end, end[1], rtol=2e-7, atol=0.1,
            err_msg="Morison recovered far-end actions do not close.",
        )
        self.assertEqual(case["engineering_status"], "REVIEW REQUIRED")


    def test_spanwise_local_z_uniform_triangular_and_piecewise_load_equilibrium(self):
        length = 10.0
        cases = {
            "uniform": (
                np.linspace(0.0, length, 81),
                np.full(81, 75.0),
            ),
            "triangular": (
                np.linspace(0.0, length, 81),
                np.linspace(0.0, 120.0, 81),
            ),
            "piecewise": (
                np.asarray([0.0, 2.0, 6.0, 8.0, 10.0]),
                np.asarray([0.0, 80.0, 80.0, 0.0, 0.0]),
            ),
        }
        gx, gw = np.polynomial.legendre.leggauss(12)
        for name, (knots, values) in cases.items():
            with self.subTest(profile=name):
                def integrate(cut, first_moment=False):
                    total = 0.0
                    for xa, xb in zip(knots[:-1], knots[1:]):
                        lo = max(float(cut), float(xa))
                        hi = float(xb)
                        if hi <= lo:
                            continue
                        points = 0.5*(hi-lo)*gx + 0.5*(hi+lo)
                        q = np.interp(points, knots, values)
                        integrand = q*(points-cut if first_moment else 1.0)
                        total += 0.5*(hi-lo)*float(np.dot(gw, integrand))
                    return total

                total_shear = integrate(0.0)
                fixed_moment = integrate(0.0, first_moment=True)
                samples = [
                    {"x_over_L": float(x/length),
                     "q_local_N_per_m": [0.0, 0.0, float(q)]}
                    for x, q in zip(knots, values)
                ]
                response = {
                    "member_responses": [{
                        "member_id": "M1",
                        "end_actions_local_N_Nm": [
                            0.0, 0.0, -total_shear, 0.0, fixed_moment, 0.0,
                            0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                        ],
                    }],
                    "joint_displacements": {"A": [0.0]*6, "B": [0.0]*6},
                }
                load_case = {"element_distributed_load_local": {"M1": samples}}
                diagram = recover_member_force_diagrams(
                    self.model, self.assembly, response, load_case, stations=37
                )[0]
                x = np.asarray(diagram["x_m"], dtype=float)
                expected_vz = np.asarray([integrate(float(cut)) for cut in x])
                expected_my = -np.asarray([
                    integrate(float(cut), first_moment=True) for cut in x
                ])
                np.testing.assert_allclose(
                    diagram["Vz_N"], expected_vz, rtol=1e-11, atol=1e-8
                )
                np.testing.assert_allclose(
                    diagram["My_Nm"], expected_my, rtol=1e-11, atol=1e-7
                )
                np.testing.assert_allclose(diagram["Vy_N"], 0.0, atol=1e-10)
                np.testing.assert_allclose(diagram["Mz_Nm"], 0.0, atol=1e-10)
                self.assertAlmostEqual(float(diagram["Vz_N"][-1]), 0.0, places=8)
                self.assertAlmostEqual(float(diagram["My_Nm"][-1]), 0.0, places=8)


    def test_cantilever_response_is_invariant_under_global_axis_rotation(self):
        # Same prismatic cantilever and local-y distributed load, represented
        # once along global Z and once along global X. This checks that the
        # transformation, load projection, restraints and response recovery
        # remain consistent when the member axis is rotated.
        q = 100.0
        length = 10.0
        horizontal_model = {
            "schema_version": "2.1",
            "joints": [
                {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
                {"joint_id": "B", "x_m": length, "y_m": 0.0, "z_m": 0.0},
            ],
            "members": [{
                "member_id": "M1", "start_joint": "A", "end_joint": "B",
                "profile_id": "P1", "local_y_reference": "GLOBAL_Z",
            }],
            "profile_catalog": [self.profile],
        }
        horizontal_assembly = assemble_global_stiffness(horizontal_model)
        vertical_case = build_load_case(self.model, self.assembly, {
            "case_id": "VERTICAL_CANTILEVER", "type": "LIVE",
            "member_load_global_N_per_m": [q, 0.0, 0.0],
        })
        horizontal_case = build_load_case(horizontal_model, horizontal_assembly, {
            "case_id": "HORIZONTAL_CANTILEVER", "type": "LIVE",
            "member_load_global_N_per_m": [0.0, 0.0, q],
        })
        vertical = solve_load_case(self.assembly, vertical_case, {"A": [True] * 6})
        horizontal = solve_load_case(
            horizontal_assembly, horizontal_case, {"A": [True] * 6}
        )

        inertia = self.assembly["element_data"][0]["section_properties"]["Iz_m4"]
        modulus = self.assembly["element_data"][0]["E_pa"]
        expected_tip = q * length**4 / (8.0 * modulus * inertia)
        self.assertAlmostEqual(
            vertical["joint_displacements"]["B"][0], expected_tip, places=10
        )
        self.assertAlmostEqual(
            horizontal["joint_displacements"]["B"][2], expected_tip, places=10
        )
        self.assertAlmostEqual(
            abs(vertical["support_reactions"]["A"][0]), q * length, places=7
        )
        self.assertAlmostEqual(
            abs(horizontal["support_reactions"]["A"][2]), q * length, places=7
        )
        self.assertAlmostEqual(
            abs(vertical["support_reactions"]["A"][4]), q * length**2 / 2.0,
            places=6,
        )
        self.assertAlmostEqual(
            abs(horizontal["support_reactions"]["A"][4]), q * length**2 / 2.0,
            places=6,
        )
        self.assertLess(vertical["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(horizontal["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertEqual(vertical["engineering_status"], "REVIEW REQUIRED")
        self.assertEqual(horizontal["engineering_status"], "REVIEW REQUIRED")


    def test_cantilever_uniform_load_response_is_invariant_to_member_segmentation(self):
        # A prismatic Euler-Bernoulli cantilever under uniform transverse load
        # has a closed-form tip displacement and support actions. Splitting the
        # same physical span into multiple frame elements must preserve them.
        length = 10.0
        q = 100.0
        profile = {
            "profile_id": "MESH_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.4, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        expected_iz = self.assembly["element_data"][0]["section_properties"]["Iz_m4"]
        expected_E = 200000.0e6
        expected_tip = q * length**4 / (8.0 * expected_E * expected_iz)
        reference = None

        for segments in (1, 2, 4, 8):
            with self.subTest(segments=segments):
                joints = [
                    {"joint_id": f"J{i}", "x_m": 0.0, "y_m": 0.0,
                     "z_m": length * i / segments}
                    for i in range(segments + 1)
                ]
                members = [
                    {"member_id": f"M{i}", "start_joint": f"J{i}",
                     "end_joint": f"J{i+1}", "profile_id": "MESH_PIPE",
                     "local_y_reference": "GLOBAL_X",
                     "material_properties": {"elastic_modulus_mpa": 200000.0}}
                    for i in range(segments)
                ]
                model = {"joints": joints, "members": members,
                         "profile_catalog": [profile]}
                assembly = assemble_global_stiffness(model)
                load_case = build_load_case(model, assembly, {
                    "case_id": f"CANTILEVER_{segments}", "type": "LIVE",
                    "member_load_global_N_per_m": [q, 0.0, 0.0],
                })
                result = solve_load_case(
                    assembly, load_case, {"J0": [True] * 6}
                )
                tip = result["joint_displacements"][f"J{segments}"][0]
                reaction = np.asarray(result["support_reactions"]["J0"])
                self.assertAlmostEqual(tip, expected_tip, delta=expected_tip * 1e-9)
                self.assertAlmostEqual(abs(reaction[0]), q * length, places=6)
                self.assertAlmostEqual(abs(reaction[4]), q * length**2 / 2.0, places=5)
                self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
                self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
                if reference is None:
                    reference = (tip, reaction.copy())
                else:
                    self.assertAlmostEqual(tip, reference[0], delta=abs(reference[0]) * 1e-9)
                    np.testing.assert_allclose(reaction, reference[1], rtol=1e-9, atol=1e-6)

    def test_portal_frame_assembly_preserves_six_rigid_body_modes(self):
        # An unconstrained connected 3D frame must have zero strain energy
        # under six independent rigid-body motions. This exercises the
        # assembled portal geometry and every member coordinate transform.
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "C", "x_m": 4.0, "y_m": 0.0, "z_m": 3.0},
            {"joint_id": "D", "x_m": 4.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {
            "profile_id": "PORTAL_RIGID_BODY", "section_shape": "PIPE",
            "outer_diameter_m": 0.30, "wall_thickness_m": 0.015,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        members = [
            {"member_id": "COL_L", "start_joint": "A", "end_joint": "B",
             "profile_id": "PORTAL_RIGID_BODY", "local_y_reference": "GLOBAL_X"},
            {"member_id": "BEAM", "start_joint": "B", "end_joint": "C",
             "profile_id": "PORTAL_RIGID_BODY", "local_y_reference": "GLOBAL_Z"},
            {"member_id": "COL_R", "start_joint": "D", "end_joint": "C",
             "profile_id": "PORTAL_RIGID_BODY", "local_y_reference": "GLOBAL_X"},
        ]
        assembly = assemble_global_stiffness({
            "joints": joints, "members": members, "profile_catalog": [profile],
        })
        stiffness = np.asarray(assembly["K_global_N_per_m"], dtype=float)
        self.assertEqual(stiffness.shape, (24, 24))
        np.testing.assert_allclose(stiffness, stiffness.T, rtol=1e-12, atol=1e-5)

        coordinates = np.asarray([
            [joint["x_m"], joint["y_m"], joint["z_m"]] for joint in joints
        ], dtype=float)
        characteristic_length = 4.0
        modes = []
        for axis in np.eye(3):
            translation = np.zeros(24)
            for i in range(len(joints)):
                translation[6*i:6*i+3] = axis
            modes.append(translation)

            rotation = np.zeros(24)
            omega = axis
            for i, position in enumerate(coordinates):
                rotation[6*i:6*i+3] = np.cross(omega, position) / characteristic_length
                rotation[6*i+3:6*i+6] = omega / characteristic_length
            modes.append(rotation)

        scale = max(1.0, float(np.linalg.norm(stiffness, ord=np.inf)))
        for index, mode in enumerate(modes):
            with self.subTest(rigid_body_mode=index):
                residual = stiffness @ mode
                self.assertLess(
                    float(np.linalg.norm(residual, ord=np.inf)) / scale,
                    1e-12,
                )



    def test_portal_frame_response_is_invariant_to_member_segmentation(self):
        # Each physical portal member is subdivided independently while
        # preserving the same geometry, section, material and rigid joints.
        # With nodal loading only, the cubic frame interpolation should
        # reproduce the same linear-elastic member response across meshes.
        base_nodes = {
            "A": np.array([0.0, 0.0, 0.0]),
            "B": np.array([0.0, 0.0, 3.0]),
            "C": np.array([4.0, 0.0, 3.0]),
            "D": np.array([4.0, 0.0, 0.0]),
        }
        physical_members = (("A", "B"), ("B", "C"), ("D", "C"))
        profile = {
            "profile_id": "PORTAL_SEG_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.30, "wall_thickness_m": 0.015,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        applied = {
            "B": [12000.0, 0.0, -18000.0, 0.0, 0.0, 2500.0],
            "C": [12000.0, 0.0, -18000.0, 0.0, 0.0, -2500.0],
        }
        reference = None
        for segment_count in (1, 2, 4, 8):
            joints = [
                {"joint_id": jid, "x_m": float(xyz[0]),
                 "y_m": float(xyz[1]), "z_m": float(xyz[2])}
                for jid, xyz in base_nodes.items()
            ]
            members = []
            for physical_index, (start, end) in enumerate(physical_members):
                p0, p1 = base_nodes[start], base_nodes[end]
                previous = start
                for segment in range(1, segment_count + 1):
                    if segment == segment_count:
                        current = end
                    else:
                        current = f"P{physical_index}_S{segment}"
                        xyz = p0 + (p1-p0) * (segment / segment_count)
                        joints.append({
                            "joint_id": current, "x_m": float(xyz[0]),
                            "y_m": float(xyz[1]), "z_m": float(xyz[2]),
                        })
                    members.append({
                        "member_id": f"M{physical_index}_S{segment}",
                        "start_joint": previous, "end_joint": current,
                        "profile_id": "PORTAL_SEG_PIPE",
                        "local_y_reference": "GLOBAL_X" if physical_index != 1 else "GLOBAL_Z",
                    })
                    previous = current

            model = {"joints": joints, "members": members, "profile_catalog": [profile]}
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": f"PORTAL_SEG_{segment_count}",
                "type": "LIVE",
                "manual_nodal_loads": applied,
            })
            restraints = {"A": [True]*6, "D": [True]*6}
            result = solve_load_case(assembly, case, restraints)
            roof = np.concatenate((
                np.asarray(result["joint_displacements"]["B"], dtype=float),
                np.asarray(result["joint_displacements"]["C"], dtype=float),
            ))
            reactions = np.concatenate((
                np.asarray(result["support_reactions"]["A"], dtype=float),
                np.asarray(result["support_reactions"]["D"], dtype=float),
            ))
            self.assertTrue(np.all(np.isfinite(roof)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["free_equilibrium_residual_ratio"], 1e-10)
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            if reference is None:
                reference = (roof, reactions)
            else:
                np.testing.assert_allclose(roof, reference[0], rtol=2e-8, atol=1e-10)
                np.testing.assert_allclose(reactions, reference[1], rtol=2e-8, atol=1e-5)


    def test_custom_pipe_rack_response_is_invariant_to_member_segmentation(self):
        # Mesh-refinement benchmark on the generated custom pipe-rack geometry.
        # Intermediate nodes are inserted on every physical member; section,
        # material, end connectivity, supports and original nodal actions stay
        # unchanged. Compare only original joints and support reactions.
        profile = {
            "profile_id": "PIPE_RACK_MESH", "section_shape": "PIPE",
            "outer_diameter_m": 0.4064, "wall_thickness_m": 0.0127,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        base_joints, base_members = build_custom_pipe_rack(
            [4.0], [3.0], [0.0, 4.0, 8.0], profile,
            add_longitudinal_bracing=True,
            add_transverse_bracing=True,
        )
        base_ids = {str(row["joint_id"]) for row in base_joints}
        base_xyz = {
            str(row["joint_id"]): np.array(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in base_joints
        }
        top_ids = sorted(
            jid for jid, xyz in base_xyz.items()
            if np.isclose(xyz[2], 8.0)
        )
        base_support_ids = sorted(
            jid for jid, xyz in base_xyz.items()
            if np.isclose(xyz[2], 0.0)
        )
        nodal_loads = {
            jid: [1000.0, 500.0, -2000.0, 100.0, 200.0, 50.0]
            for jid in top_ids
        }
        reference = None

        for segment_count in (1, 2, 4):
            with self.subTest(segment_count=segment_count):
                joints = [dict(row) for row in base_joints]
                members = []
                for member_index, member in enumerate(base_members):
                    start = str(member["start_joint"])
                    end = str(member["end_joint"])
                    p0, p1 = base_xyz[start], base_xyz[end]
                    previous = start
                    for segment in range(1, segment_count + 1):
                        if segment == segment_count:
                            current = end
                        else:
                            current = f"MR{member_index}_S{segment}"
                            xyz = p0 + (p1 - p0) * (segment / segment_count)
                            joints.append({
                                "joint_id": current,
                                "x_m": float(xyz[0]),
                                "y_m": float(xyz[1]),
                                "z_m": float(xyz[2]),
                            })
                        refined = dict(member)
                        refined["member_id"] = (
                            f"{member['member_id']}_S{segment}"
                        )
                        refined["start_joint"] = previous
                        refined["end_joint"] = current
                        delta = p1 - p0
                        refined["local_y_reference"] = (
                            "GLOBAL_X"
                            if abs(delta[0]) < 1e-12 and abs(delta[1]) < 1e-12
                            else "GLOBAL_Z"
                        )
                        members.append(refined)
                        previous = current

                model = {
                    "joints": joints,
                    "members": members,
                    "profile_catalog": [profile],
                }
                assembly = assemble_global_stiffness(model)
                load = build_load_case(model, assembly, {
                    "case_id": f"PIPE_RACK_MESH_{segment_count}",
                    "type": "LIVE",
                    "manual_nodal_loads": nodal_loads,
                })
                restraints = {jid: [True] * 6 for jid in base_support_ids}
                result = solve_load_case(assembly, load, restraints)

                original_displacements = np.concatenate([
                    np.asarray(result["joint_displacements"][jid], dtype=float)
                    for jid in sorted(base_ids)
                ])
                reactions = np.concatenate([
                    np.asarray(result["support_reactions"][jid], dtype=float)
                    for jid in base_support_ids
                ])
                self.assertTrue(np.all(np.isfinite(original_displacements)))
                self.assertTrue(np.all(np.isfinite(reactions)))
                self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
                self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
                self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

                if reference is None:
                    reference = (original_displacements, reactions)
                else:
                    np.testing.assert_allclose(
                        original_displacements, reference[0],
                        rtol=2e-8, atol=1e-10,
                    )
                    np.testing.assert_allclose(
                        reactions, reference[1], rtol=2e-8, atol=1e-5
                    )



    def test_custom_pipe_rack_response_is_invariant_to_member_mesh_subdivision(self):
        # Generated multi-bay, multi-tier rack: subdivide every physical
        # member while preserving geometry, section, material and loading.
        # This is a linear beam mesh-invariance benchmark, not a continuum
        # convergence or design-code compliance assessment.
        profile = {
            "profile_id": "RACK_MESH_PIPE", "section_shape": "PIPE",
            "outer_diameter_m": 0.35, "wall_thickness_m": 0.018,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        base_joints, base_members = build_custom_pipe_rack(
            x_bay_spacings_m=[4.0, 5.0],
            y_bay_spacings_m=[3.0],
            tier_elevations_m=[0.0, 4.0, 8.0],
            profile=profile,
            add_longitudinal_bracing=True,
            add_transverse_bracing=True,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in base_joints
        }
        base_supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        top_ids = sorted(
            jid for jid, xyz in coordinates.items()
            if abs(xyz[2] - 8.0) < 1e-12
        )
        applied = {
            jid: [1000.0, 500.0, -2000.0, 0.0, 0.0, 0.0]
            for jid in top_ids
        }

        reference = None
        for subdivisions in (1, 2, 4):
            joints = [dict(row) for row in base_joints]
            members = []
            for member_index, member in enumerate(base_members):
                p0 = coordinates[member["start_joint"]]
                p1 = coordinates[member["end_joint"]]
                previous = member["start_joint"]
                for segment in range(1, subdivisions + 1):
                    if segment == subdivisions:
                        current = member["end_joint"]
                    else:
                        current = f"MESH_{subdivisions}_{member_index}_{segment}"
                        xyz = p0 + (p1 - p0) * (segment / subdivisions)
                        joints.append({
                            "joint_id": current,
                            "x_m": float(xyz[0]),
                            "y_m": float(xyz[1]),
                            "z_m": float(xyz[2]),
                        })
                    row = dict(member)
                    row["member_id"] = f"{member['member_id']}_S{segment}"
                    row["start_joint"] = previous
                    row["end_joint"] = current
                    # The generator's vertical columns need a horizontal
                    # local-y reference; GLOBAL_Z is parallel to those axes.
                    delta = p1 - p0
                    row["local_y_reference"] = (
                        "GLOBAL_X"
                        if abs(delta[0]) < 1e-12 and abs(delta[1]) < 1e-12
                        else "GLOBAL_Z"
                    )
                    members.append(row)
                    previous = current

            model = {
                "schema_version": "2.1",
                "joints": joints,
                "members": members,
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": f"PIPE_RACK_MESH_{subdivisions}",
                "type": "LIVE",
                "manual_nodal_loads": applied,
            })
            result = solve_load_case(assembly, case, base_supports)
            roof = np.concatenate([
                np.asarray(result["joint_displacements"][jid], dtype=float)
                for jid in top_ids
            ])
            reactions = np.concatenate([
                np.asarray(result["support_reactions"][jid], dtype=float)
                for jid in sorted(base_supports)
            ])
            self.assertTrue(np.all(np.isfinite(roof)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
            if reference is None:
                reference = (roof, reactions)
            else:
                np.testing.assert_allclose(roof, reference[0], rtol=5e-8, atol=1e-10)
                np.testing.assert_allclose(reactions, reference[1], rtol=5e-8, atol=1e-5)

    def test_fixed_jacket_response_is_invariant_to_member_mesh_subdivision(self):
        # Subdivide every member of a tapered four-leg jacket while preserving
        # original joints, member properties, supports and nodal loading.
        profile = {
            "profile_id": "JACKET_MESH_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 1.0,
            "wall_thickness_m": 0.04,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        base_joints, base_members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in base_joints
        }
        base_supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        top_ids = sorted(
            jid for jid, xyz in coordinates.items()
            if abs(xyz[2] - 24.0) < 1e-12
        )
        applied = {
            jid: [25000.0, 12000.0, -50000.0, 0.0, 0.0, 0.0]
            for jid in top_ids
        }

        reference = None
        for subdivisions in (1, 2, 4):
            with self.subTest(subdivisions=subdivisions):
                joints = [dict(row) for row in base_joints]
                members = []
                for member_index, member in enumerate(base_members):
                    p0 = coordinates[member["start_joint"]]
                    p1 = coordinates[member["end_joint"]]
                    previous = member["start_joint"]
                    delta = p1 - p0
                    local_y = (
                        "GLOBAL_X"
                        if abs(delta[0]) < 1e-12 and abs(delta[1]) < 1e-12
                        else "GLOBAL_Z"
                    )
                    for segment in range(1, subdivisions + 1):
                        if segment == subdivisions:
                            current = member["end_joint"]
                        else:
                            current = f"JACKET_MESH_{subdivisions}_{member_index}_{segment}"
                            xyz = p0 + (p1 - p0) * (segment / subdivisions)
                            joints.append({
                                "joint_id": current,
                                "x_m": float(xyz[0]),
                                "y_m": float(xyz[1]),
                                "z_m": float(xyz[2]),
                            })
                        row = dict(member)
                        row["member_id"] = f"{member['member_id']}_S{segment}"
                        row["start_joint"] = previous
                        row["end_joint"] = current
                        row["profile_id"] = profile["profile_id"]
                        row["local_y_reference"] = local_y
                        members.append(row)
                        previous = current

                model = {
                    "schema_version": "2.1",
                    "joints": joints,
                    "members": members,
                    "profile_catalog": [profile],
                }
                assembly = assemble_global_stiffness(model)
                load = build_load_case(model, assembly, {
                    "case_id": f"JACKET_MESH_{subdivisions}",
                    "type": "LIVE",
                    "manual_nodal_loads": applied,
                })
                result = solve_load_case(assembly, load, base_supports)
                roof = np.concatenate([
                    np.asarray(result["joint_displacements"][jid], dtype=float)
                    for jid in top_ids
                ])
                reactions = np.concatenate([
                    np.asarray(result["support_reactions"][jid], dtype=float)
                    for jid in sorted(base_supports)
                ])
                self.assertTrue(np.all(np.isfinite(roof)))
                self.assertTrue(np.all(np.isfinite(reactions)))
                self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
                self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
                self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
                if reference is None:
                    reference = (roof, reactions)
                else:
                    np.testing.assert_allclose(roof, reference[0], rtol=5e-8, atol=1e-10)
                    np.testing.assert_allclose(reactions, reference[1], rtol=5e-8, atol=1e-5)


    def test_fixed_jacket_response_is_invariant_to_member_end_orientation(self):
        # Reversing start/end on every member must not change the physical
        # response of this circular-tube frame when the same nodal actions and
        # supports are retained. This checks local/global transformation and
        # member-end DOF ordering, not nonlinear or code-level behaviour.
        profile = {
            "profile_id": "JACKET_ORIENTATION_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        base_joints, base_members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in base_joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        top_ids = sorted(
            jid for jid, xyz in coordinates.items()
            if abs(xyz[2] - 24.0) < 1e-12
        )
        applied = {
            jid: [18000.0, -9000.0, -35000.0, 500.0, -250.0, 100.0]
            for jid in top_ids
        }

        response_sets = []
        for reverse in (False, True):
            members = []
            for member in base_members:
                row = dict(member)
                start = row["start_joint"]
                end = row["end_joint"]
                delta = coordinates[end] - coordinates[start]
                row["profile_id"] = profile["profile_id"]
                row["local_y_reference"] = (
                    "GLOBAL_X"
                    if abs(delta[0]) < 1e-12 and abs(delta[1]) < 1e-12
                    else "GLOBAL_Z"
                )
                if reverse:
                    row["start_joint"], row["end_joint"] = end, start
                members.append(row)

            model = {
                "schema_version": "2.1",
                "joints": [dict(row) for row in base_joints],
                "members": members,
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": "JACKET_ORIENTATION_REVERSED" if reverse else "JACKET_ORIENTATION_BASE",
                "type": "LIVE",
                "manual_nodal_loads": applied,
            })
            result = solve_load_case(assembly, case, supports)
            recovered = recover_member_force_diagrams(
                model, assembly, result, case, stations=41
            )
            stress_by_member = {
                row["member_id"]: {
                    field: np.asarray(row[field], dtype=float)
                    for field in (
                        "max_abs_normal_stress_Pa",
                        "estimated_max_shear_stress_Pa",
                        "max_von_mises_Pa",
                    )
                }
                for row in recovered
            }
            displacement = np.concatenate([
                np.asarray(result["joint_displacements"][jid], dtype=float)
                for jid in sorted(coordinates)
            ])
            reactions = np.concatenate([
                np.asarray(result["support_reactions"][jid], dtype=float)
                for jid in sorted(supports)
            ])
            self.assertTrue(np.all(np.isfinite(displacement)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
            response_sets.append((displacement, reactions))

        np.testing.assert_allclose(
            response_sets[1][0], response_sets[0][0], rtol=2e-8, atol=1e-10
        )
        np.testing.assert_allclose(
            response_sets[1][1], response_sets[0][1], rtol=2e-8, atol=1e-5
        )


    def test_fixed_jacket_rhs_response_is_invariant_to_member_end_orientation(self):
        # Anisotropic RHS members exercise local-axis transformation and section
        # roll handling. Reversing each member must preserve global response.
        profile = {
            "profile_id": "JACKET_ORIENTATION_RHS",
            "section_shape": "RHS",
            "section_width_m": 0.60,
            "section_depth_m": 0.30,
            "wall_thickness_m": 0.020,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        base_joints, base_members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in base_joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        top_ids = sorted(
            jid for jid, xyz in coordinates.items()
            if abs(xyz[2] - 24.0) < 1e-12
        )
        applied = {
            jid: [18000.0, -9000.0, -35000.0, 500.0, -250.0, 100.0]
            for jid in top_ids
        }
        responses = []
        stress_responses = []
        for reverse in (False, True):
            members = []
            for member in base_members:
                row = dict(member)
                start, end = row["start_joint"], row["end_joint"]
                delta = coordinates[end] - coordinates[start]
                row["profile_id"] = profile["profile_id"]
                row["local_y_reference"] = (
                    "GLOBAL_X"
                    if abs(delta[0]) < 1e-12 and abs(delta[1]) < 1e-12
                    else "GLOBAL_Z"
                )
                # Reversing local x also reverses local z. Negate roll
                # to preserve the same physical section orientation.
                row["section_roll_deg"] = -23.0 if reverse else 23.0
                if reverse:
                    row["start_joint"], row["end_joint"] = end, start
                members.append(row)
            model = {
                "schema_version": "2.1",
                "joints": [dict(row) for row in base_joints],
                "members": members,
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": "JACKET_RHS_REVERSED" if reverse else "JACKET_RHS_BASE",
                "type": "LIVE",
                "manual_nodal_loads": applied,
            })
            result = solve_load_case(assembly, case, supports)
            displacement = np.concatenate([
                np.asarray(result["joint_displacements"][jid], dtype=float)
                for jid in sorted(coordinates)
            ])
            reactions = np.concatenate([
                np.asarray(result["support_reactions"][jid], dtype=float)
                for jid in sorted(supports)
            ])
            self.assertTrue(np.all(np.isfinite(displacement)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
            recovered = recover_member_force_diagrams(
                model, assembly, result, case, stations=31
            )
            stress_by_member = {
                row["member_id"]: {
                    field: np.asarray(row[field], dtype=float)
                    for field in (
                        "max_abs_normal_stress_Pa",
                        "estimated_max_shear_stress_Pa",
                        "max_von_mises_Pa",
                    )
                }
                for row in recovered
            }
            responses.append((displacement, reactions))
            stress_responses.append(stress_by_member)

        np.testing.assert_allclose(
            responses[1][0], responses[0][0], rtol=2e-8, atol=1e-10
        )
        np.testing.assert_allclose(
            responses[1][1], responses[0][1], rtol=2e-8, atol=1e-5
        )
        self.assertEqual(set(stress_responses[0]), set(stress_responses[1]))
        for member_id in stress_responses[0]:
            for field in (
                "max_abs_normal_stress_Pa",
                "estimated_max_shear_stress_Pa",
                "max_von_mises_Pa",
            ):
                # Reversing member end order reverses the spanwise station
                # coordinate. Compare the same physical sections in reverse.
                np.testing.assert_allclose(
                    stress_responses[1][member_id][field],
                    stress_responses[0][member_id][field][::-1],
                    rtol=3e-7, atol=2e-3,
                    err_msg=f"{field} changed under RHS member reversal: {member_id}",
                )


    def test_fixed_jacket_reversing_global_nodal_load_reverses_linear_response(self):
        # Linear elastic response to a complete sign reversal of the applied
        # nodal action vector must reverse displacement and support reactions.
        profile = {
            "profile_id": "JACKET_LOAD_SIGN_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        top_ids = sorted(
            jid for jid, xyz in coordinates.items()
            if abs(xyz[2] - 24.0) < 1e-12
        )
        action = np.asarray([18000.0, -9000.0, -35000.0, 500.0, -250.0, 100.0])
        response = []
        for sign in (1.0, -1.0):
            applied = {jid: (sign * action).tolist() for jid in top_ids}
            model = {
                "schema_version": "2.1",
                "joints": [dict(row) for row in joints],
                "members": [dict(row) for row in members],
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": "JACKET_LOAD_POS" if sign > 0 else "JACKET_LOAD_NEG",
                "type": "LIVE",
                "manual_nodal_loads": applied,
            })
            result = solve_load_case(assembly, case, supports)
            displacement = np.concatenate([
                np.asarray(result["joint_displacements"][jid], dtype=float)
                for jid in sorted(coordinates)
            ])
            reactions = np.concatenate([
                np.asarray(result["support_reactions"][jid], dtype=float)
                for jid in sorted(supports)
            ])
            self.assertTrue(np.all(np.isfinite(displacement)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
            response.append((displacement, reactions))

        np.testing.assert_allclose(
            response[1][0], -response[0][0], rtol=2e-8, atol=1e-10
        )
        np.testing.assert_allclose(
            response[1][1], -response[0][1], rtol=2e-8, atol=1e-5
        )


    def test_fixed_jacket_reversing_global_member_distributed_load_reverses_response(self):
        # Apply a uniform global distributed load to every jacket member.
        # Reversing its vector must reverse linear displacements and reactions.
        profile = {
            "profile_id": "JACKET_DISTRIBUTED_SIGN_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        q_global = np.asarray([1200.0, -450.0, 300.0])
        responses = []
        for sign in (1.0, -1.0):
            model = {
                "schema_version": "2.1",
                "joints": [dict(row) for row in joints],
                "members": [dict(row) for row in members],
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": "JACKET_MEMBER_Q_POS" if sign > 0 else "JACKET_MEMBER_Q_NEG",
                "type": "LIVE",
                "member_load_global_N_per_m": (sign * q_global).tolist(),
            })
            result = solve_load_case(assembly, case, supports)
            displacement = np.concatenate([
                np.asarray(result["joint_displacements"][jid], dtype=float)
                for jid in sorted(coordinates)
            ])
            reactions = np.concatenate([
                np.asarray(result["support_reactions"][jid], dtype=float)
                for jid in sorted(supports)
            ])
            self.assertTrue(np.all(np.isfinite(displacement)))
            self.assertTrue(np.all(np.isfinite(reactions)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
            responses.append((displacement, reactions))

        np.testing.assert_allclose(
            responses[1][0], -responses[0][0], rtol=5e-8, atol=1e-10
        )
        np.testing.assert_allclose(
            responses[1][1], -responses[0][1], rtol=5e-8, atol=1e-5
        )


    def test_fixed_jacket_global_distributed_load_resultant_and_moment_match_support_reactions(self):
        # Independent rigid-body equilibrium check for uniform global line load
        # applied to members with vertical, horizontal and diagonal orientations.
        profile = {
            "profile_id": "JACKET_GLOBAL_Q_EQUILIBRIUM_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        q_global = np.asarray([850.0, -375.0, 225.0])
        applied_force = np.zeros(3)
        applied_moment = np.zeros(3)
        for member in members:
            start = coordinates[member["start_joint"]]
            end = coordinates[member["end_joint"]]
            delta = end - start
            length = float(np.linalg.norm(delta))
            resultant = q_global * length
            midpoint = 0.5 * (start + end)
            applied_force += resultant
            applied_moment += np.cross(midpoint, resultant)

        model = {
            "schema_version": "2.1",
            "joints": [dict(row) for row in joints],
            "members": [dict(row) for row in members],
            "profile_catalog": [profile],
        }
        assembly = assemble_global_stiffness(model)
        case = build_load_case(model, assembly, {
            "case_id": "JACKET_GLOBAL_Q_EQUILIBRIUM",
            "type": "LIVE",
            "member_load_global_N_per_m": q_global.tolist(),
        })
        result = solve_load_case(assembly, case, supports)

        reaction_force = np.zeros(3)
        reaction_moment = np.zeros(3)
        for joint_id, values in result["support_reactions"].items():
            action = np.asarray(values, dtype=float)
            reaction_force += action[:3]
            reaction_moment += action[3:] + np.cross(
                coordinates[joint_id], action[:3]
            )

        np.testing.assert_allclose(
            reaction_force + applied_force, np.zeros(3),
            rtol=1e-9, atol=1e-5,
        )
        np.testing.assert_allclose(
            reaction_moment + applied_moment, np.zeros(3),
            rtol=1e-9, atol=1e-4,
        )
        self.assertEqual(set(result["support_reactions"]), set(supports))
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")


    def test_fixed_jacket_member_end_actions_assemble_to_support_reactions(self):
        # Transform each member's local end actions to global coordinates and
        # assemble them at joints. At restrained base joints, the assembled
        # member-end actions must match the solver's support reaction vector.
        profile = {
            "profile_id": "JACKET_END_ACTION_CHECK_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        model = {
            "schema_version": "2.1",
            "joints": [dict(row) for row in joints],
            "members": [dict(row) for row in members],
            "profile_catalog": [profile],
        }
        assembly = assemble_global_stiffness(model)
        q_global = np.asarray([650.0, -275.0, 180.0])
        case = build_load_case(model, assembly, {
            "case_id": "JACKET_END_ACTION_DISTRIBUTED",
            "type": "LIVE",
            "member_load_global_N_per_m": q_global.tolist(),
        })
        result = solve_load_case(assembly, case, supports)

        assembled_joint_actions = {
            jid: np.zeros(6, dtype=float) for jid in coordinates
        }
        element_by_id = {
            row["member_id"]: row for row in assembly["element_data"]
        }
        member_by_id = {row["member_id"]: row for row in members}
        for response in result["member_responses"]:
            mid = response["member_id"]
            member = member_by_id[mid]
            rotation = np.asarray(
                element_by_id[mid]["rotation_local_from_global"], dtype=float
            )
            local_ends = np.asarray(
                response["end_actions_local_N_Nm"], dtype=float
            ).reshape(2, 6)
            for joint_id, local_action in zip(
                (member["start_joint"], member["end_joint"]), local_ends
            ):
                global_action = np.concatenate((
                    rotation.T @ local_action[:3],
                    rotation.T @ local_action[3:],
                ))
                assembled_joint_actions[joint_id] += global_action

        for joint_id in supports:
            np.testing.assert_allclose(
                assembled_joint_actions[joint_id],
                np.asarray(result["support_reactions"][joint_id], dtype=float),
                rtol=2e-8, atol=2e-5,
                err_msg=f"Member-end action assembly mismatch at support {joint_id}",
            )
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")


    def test_fixed_jacket_spanwise_force_diagrams_close_member_equilibrium(self):
        # Independently integrate the sampled local distributed loads and
        # recovered shears along every vertical, horizontal and diagonal member.
        profile = {
            "profile_id": "JACKET_SPANWISE_EQUILIBRIUM_PIPE",
            "section_shape": "PIPE",
            "outer_diameter_m": 0.8,
            "wall_thickness_m": 0.035,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)",
            bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0,
            height_m=24.0, bays_z=3,
            profile=profile,
        )
        coordinates = {
            row["joint_id"]: np.asarray(
                [row["x_m"], row["y_m"], row["z_m"]], dtype=float
            )
            for row in joints
        }
        supports = {
            jid: [True] * 6 for jid, xyz in coordinates.items()
            if abs(xyz[2]) < 1e-12
        }
        model = {
            "schema_version": "2.1",
            "joints": [dict(row) for row in joints],
            "members": [dict(row) for row in members],
            "profile_catalog": [profile],
        }
        assembly = assemble_global_stiffness(model)
        q_global = np.asarray([725.0, -315.0, 190.0])
        case = build_load_case(model, assembly, {
            "case_id": "JACKET_SPANWISE_MEMBER_EQUILIBRIUM",
            "type": "LIVE",
            "member_load_global_N_per_m": q_global.tolist(),
        })
        result = solve_load_case(assembly, case, supports)
        diagrams = recover_member_force_diagrams(
            model, assembly, result, case, stations=201
        )
        self.assertEqual(len(diagrams), len(members))
        response_by_id = {
            row["member_id"]: np.asarray(
                row["end_actions_local_N_Nm"], dtype=float
            ).reshape(2, 6)
            for row in result["member_responses"]
        }
        distributed = case["element_distributed_load_local"]

        checked_orientations = set()
        for diagram in diagrams:
            mid = diagram["member_id"]
            member = next(row for row in members if row["member_id"] == mid)
            start = coordinates[member["start_joint"]]
            end = coordinates[member["end_joint"]]
            length = float(np.linalg.norm(end - start))
            direction = (end - start) / length
            orientation = (
                "vertical" if abs(direction[2]) > 0.95
                else "horizontal" if abs(direction[2]) < 1e-10
                else "diagonal"
            )
            checked_orientations.add(orientation)

            x = np.asarray(diagram["x_m"], dtype=float)
            self.assertEqual(len(x), 201)
            self.assertAlmostEqual(float(x[0]), 0.0, places=12)
            self.assertAlmostEqual(float(x[-1]), length, places=10)
            end_actions = response_by_id[mid]
            np.testing.assert_allclose(
                [diagram["N_N"][0], diagram["Vy_N"][0],
                 diagram["Vz_N"][0], diagram["My_Nm"][0],
                 diagram["Mz_Nm"][0], diagram["T_Nm"][0]],
                [-end_actions[0, 0], -end_actions[0, 1],
                 -end_actions[0, 2], -end_actions[0, 4],
                 -end_actions[0, 5], -end_actions[0, 3]],
                rtol=1e-10, atol=1e-8,
            )

            samples = distributed[mid]
            sx = np.asarray([row["x_over_L"] for row in samples], dtype=float)
            sq = np.asarray(
                [row["q_local_N_per_m"] for row in samples], dtype=float
            )
            qx = np.interp(x / length, sx, sq[:, 0])
            qy = np.interp(x / length, sx, sq[:, 1])
            qz = np.interp(x / length, sx, sq[:, 2])
            expected_n_end = -end_actions[0, 0] - np.trapezoid(qx, x)
            expected_vy_end = -end_actions[0, 1] - np.trapezoid(qy, x)
            expected_vz_end = -end_actions[0, 2] - np.trapezoid(qz, x)
            self.assertAlmostEqual(
                float(diagram["N_N"][-1]), expected_n_end, delta=2e-5
            )
            self.assertAlmostEqual(
                float(diagram["Vy_N"][-1]), expected_vy_end, delta=2e-5
            )
            self.assertAlmostEqual(
                float(diagram["Vz_N"][-1]), expected_vz_end, delta=2e-5
            )

            # Independent station-wise integration of the recovered shears
            # must reproduce the recovered bending-moment change.
            integral_vy = float(np.sum(
                0.5 * (np.asarray(diagram["Vy_N"][:-1]) +
                       np.asarray(diagram["Vy_N"][1:])) * np.diff(x)
            ))
            integral_vz = float(np.sum(
                0.5 * (np.asarray(diagram["Vz_N"][:-1]) +
                       np.asarray(diagram["Vz_N"][1:])) * np.diff(x)
            ))
            expected_mz_end = float(diagram["Mz_Nm"][0]) - integral_vy
            expected_my_end = float(diagram["My_Nm"][0]) + integral_vz
            self.assertAlmostEqual(
                float(diagram["Mz_Nm"][-1]), expected_mz_end, delta=2e-2
            )
            self.assertAlmostEqual(
                float(diagram["My_Nm"][-1]), expected_my_end, delta=2e-2
            )

            # The recovered far-end section actions must close against the
            # element's far-end nodal resisting actions in the same local
            # coordinate system. This independently checks the endpoint
            # sign convention for all six resultants.
            recovered_far_end = np.asarray([
                diagram["N_N"][-1], diagram["Vy_N"][-1],
                diagram["Vz_N"][-1], diagram["T_Nm"][-1],
                diagram["My_Nm"][-1], diagram["Mz_Nm"][-1],
            ], dtype=float)
            expected_far_end = np.asarray([
                end_actions[1, 0], end_actions[1, 1],
                end_actions[1, 2], end_actions[1, 3],
                end_actions[1, 4], end_actions[1, 5],
            ], dtype=float)
            np.testing.assert_allclose(
                recovered_far_end, expected_far_end,
                rtol=2e-8, atol=2e-5,
                err_msg=f"Recovered far-end section action mismatch for {mid}",
            )

            # No distributed torsional line action exists in this load case;
            # therefore recovered torque must remain constant spanwise.
            torque = np.asarray(diagram["T_Nm"], dtype=float)
            self.assertTrue(np.all(np.isfinite(torque)))
            np.testing.assert_allclose(
                torque, np.full_like(torque, -end_actions[0, 3]),
                rtol=1e-12, atol=1e-8,
            )
            self.assertTrue(np.all(np.isfinite(diagram["max_von_mises_Pa"])))
            self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")

        self.assertEqual(checked_orientations, {"vertical", "horizontal", "diagonal"})
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")


    def test_member_force_recovery_is_station_count_invariant_at_shared_stations(self):
        # Recovery integrates the piecewise-linear load field between its
        # actual load knots. Increasing the display/recovery station count
        # must not change resultants at locations shared by both grids.
        case = build_load_case(self.model, self.assembly, {
            "case_id": "STATION_COUNT_LIVE",
            "type": "LIVE",
            "member_load_global_N_per_m": [125.0, -80.0, 45.0],
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        counts = (21, 41, 81, 161)
        diagrams = {
            count: recover_member_force_diagrams(
                self.model, self.assembly, result, case, stations=count
            )[0]
            for count in counts
        }
        fields = ("N_N", "Vy_N", "Vz_N", "T_Nm", "My_Nm", "Mz_Nm")
        # 21 stations are every 8th point on the 161-station grid;
        # 41 are every 4th; 81 are every 2nd.
        for coarse_count, stride in ((21, 8), (41, 4), (81, 2)):
            coarse = diagrams[coarse_count]
            fine = diagrams[161]
            np.testing.assert_allclose(
                coarse["x_over_L"],
                np.asarray(fine["x_over_L"])[::stride],
                rtol=0.0, atol=1e-14,
            )
            for field in fields:
                np.testing.assert_allclose(
                    coarse[field],
                    np.asarray(fine[field])[::stride],
                    rtol=2e-11, atol=2e-8,
                    err_msg=(
                        f"{field} changed at shared stations for "
                        f"{coarse_count} versus 161 stations"
                    ),
                )
        for count, diagram in diagrams.items():
            self.assertEqual(len(diagram["x_over_L"]), count)
            self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")
            self.assertTrue(np.all(np.isfinite(diagram["max_von_mises_Pa"])))
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)


    def test_cantilever_recovered_peak_bending_moment_matches_closed_form_across_station_counts(self):
        q = 100.0
        length = 10.0
        case = build_load_case(self.model, self.assembly, {
            "case_id": "CANTILEVER_RECOVERY_PEAK",
            "type": "LIVE",
            "member_load_global_N_per_m": [q, 0.0, 0.0],
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        expected_peak_moment = q * length**2 / 2.0
        peak_moments = []
        peak_stresses = []
        for count in (21, 41, 81, 161, 401):
            diagram = recover_member_force_diagrams(
                self.model, self.assembly, result, case, stations=count
            )[0]
            moment = np.asarray(diagram["Mz_Nm"], dtype=float)
            stress = np.asarray(diagram["max_abs_normal_stress_Pa"], dtype=float)
            peak_moments.append(float(np.max(np.abs(moment))))
            peak_stresses.append(float(np.max(stress)))
            self.assertEqual(len(moment), count)
            self.assertTrue(np.all(np.isfinite(moment)))
            self.assertTrue(np.all(np.isfinite(stress)))
            self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")

        # The cantilever's peak bending moment occurs at the fixed endpoint,
        # which is present in every station grid. This is an analytical
        # recovery benchmark, not a general claim that arbitrary interior
        # stress extrema are station-independent.
        np.testing.assert_allclose(
            peak_moments, np.full(len(peak_moments), expected_peak_moment),
            rtol=2e-9, atol=2e-6,
        )
        self.assertTrue(all(value > 0.0 for value in peak_stresses))
        np.testing.assert_allclose(
            peak_stresses, np.full(len(peak_stresses), peak_stresses[0]),
            rtol=2e-9, atol=2e-5,
        )
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)


    def test_recovery_captures_interior_bending_moment_extremum_under_sign_changing_linear_load(self):
        # q_y(x)=q0*(1-1.5*x/L) changes sign. The recovered shear is
        # q0*L*(1/4-r+3*r**2/4), so V=0 at r=x/L=1/3 and the
        # bending-moment magnitude has an interior maximum q0*L**2/27.
        q0 = 100.0
        length = 10.0
        sample_x = np.linspace(0.0, 1.0, 101)
        samples = [
            {
                "x_over_L": float(r),
                "q_local_N_per_m": [0.0, float(q0 * (1.0 - 1.5 * r)), 0.0],
            }
            for r in sample_x
        ]
        # End actions are selected to satisfy the exact fixed-end shear and
        # zero fixed-end moment for this self-equilibrating signed load field.
        end_actions = np.zeros(12)
        end_actions[1] = -q0 * length / 4.0
        response = {
            "member_responses": [{
                "member_id": "M1",
                "end_actions_local_N_Nm": end_actions.tolist(),
            }],
        }
        load_case = {"element_distributed_load_local": {"M1": samples}}
        expected_peak = q0 * length**2 / 27.0
        section = self.assembly["element_data"][0]["section_properties"]
        expected_peak_normal_stress = expected_peak * (self.profile["outer_diameter_m"] / 2.0) / section["Iz_m4"]
        for count in (31, 61, 121, 241, 481):
            with self.subTest(stations=count):
                diagram = recover_member_force_diagrams(
                    self.model, self.assembly, response, load_case, stations=count
                )[0]
                x = np.asarray(diagram["x_m"], dtype=float)
                moment = np.asarray(diagram["Mz_Nm"], dtype=float)
                peak_index = int(np.argmax(np.abs(moment)))
                self.assertAlmostEqual(x[peak_index], length / 3.0, places=10)
                self.assertAlmostEqual(
                    abs(moment[peak_index]), expected_peak, delta=2e-8
                )
                self.assertAlmostEqual(moment[-1], 0.0, delta=2e-8)
                # At the interior shear-zero station, transverse shear and
                # torsion vanish; the extreme-fibre normal stress therefore
                # equals |M_z|*c/I_z and von Mises equals its magnitude.
                self.assertAlmostEqual(
                    float(diagram["max_abs_normal_stress_Pa"][peak_index]),
                    expected_peak_normal_stress, delta=2e-5,
                )
                self.assertAlmostEqual(
                    float(diagram["max_von_mises_Pa"][peak_index]),
                    expected_peak_normal_stress, delta=2e-5,
                )
                self.assertTrue(np.all(np.isfinite(diagram["max_von_mises_Pa"])))
                self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")


    def test_combined_axial_biaxial_bending_and_shear_stress_recovery_matches_independent_section_calculation(self):
        # Exercise the solver-generated response under simultaneous axial,
        # two-plane bending and transverse shear. Recompute the section stress
        # envelope independently from the recovered resultants.
        q_global = np.asarray([120.0, -80.0, 45.0])
        case = build_load_case(self.model, self.assembly, {
            "case_id": "COMBINED_AXIAL_BIAXIAL_SHEAR",
            "type": "LIVE",
            "member_load_global_N_per_m": q_global.tolist(),
        })
        result = solve_load_case(self.assembly, case, self.restraints)
        diagram = recover_member_force_diagrams(
            self.model, self.assembly, result, case, stations=121
        )[0]

        section = self.assembly["element_data"][0]["section_properties"]
        area = float(section["area_m2"])
        iy = float(section["Iy_m4"])
        iz = float(section["Iz_m4"])
        do = float(self.profile["outer_diameter_m"])
        thickness = float(self.profile["wall_thickness_m"])
        c = do / 2.0
        shear_area = 2.0 * thickness * (do - thickness)

        n = np.asarray(diagram["N_N"], dtype=float)
        vy = np.asarray(diagram["Vy_N"], dtype=float)
        vz = np.asarray(diagram["Vz_N"], dtype=float)
        torque = np.asarray(diagram["T_Nm"], dtype=float)
        my = np.asarray(diagram["My_Nm"], dtype=float)
        mz = np.asarray(diagram["Mz_Nm"], dtype=float)

        bending = np.hypot(my * c / iy, mz * c / iz)
        axial = n / area
        expected_normal = np.maximum(
            np.abs(axial + bending), np.abs(axial - bending)
        )
        transverse_shear = 1.5 * np.maximum(
            np.abs(vy) / shear_area, np.abs(vz) / shear_area
        )
        torsional_shear = np.abs(torque) * c / float(section["J_m4"])
        combined_shear = np.hypot(transverse_shear, torsional_shear)
        expected_vm = np.sqrt(expected_normal**2 + 3.0 * combined_shear**2)

        np.testing.assert_allclose(
            diagram["max_abs_normal_stress_Pa"], expected_normal,
            rtol=2e-12, atol=1e-8,
        )
        np.testing.assert_allclose(
            diagram["estimated_max_shear_stress_Pa"], combined_shear,
            rtol=2e-12, atol=1e-8,
        )
        np.testing.assert_allclose(
            diagram["max_von_mises_Pa"], expected_vm,
            rtol=2e-12, atol=1e-8,
        )
        self.assertGreater(float(np.max(np.abs(n))), 0.0)
        self.assertGreater(float(np.max(np.abs(my))), 0.0)
        self.assertGreater(float(np.max(np.abs(mz))), 0.0)
        self.assertGreater(float(np.max(np.abs(vy))), 0.0)
        self.assertGreater(float(np.max(np.abs(vz))), 0.0)
        self.assertTrue(np.all(np.isfinite(expected_vm)))
        self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
        self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
        self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")


    def test_rhs_section_roll_stress_recovery_matches_independent_four_corner_calculation(self):
        # Check all four extreme-fibre stress corners for a non-square RHS.
        # Run two section-roll orientations so the recovered local My/Mz
        # components are checked against the corresponding section inertias.
        profile = {
            "profile_id": "RHS_STRESS",
            "section_shape": "RHS",
            "section_width_m": 0.60,
            "section_depth_m": 0.30,
            "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": -10.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
        ]
        member = {
            "member_id": "RHS_MEMBER",
            "start_joint": "A",
            "end_joint": "B",
            "profile_id": "RHS_STRESS",
            "local_y_reference": "GLOBAL_X",
        }
        global_load = [120.0, -80.0, 45.0]
        observed_corner_stresses = []

        for roll in (0.0, 90.0):
            model = {
                "schema_version": "2.1",
                "joints": joints,
                "members": [{**member, "section_roll_deg": roll}],
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": f"RHS_ROLL_{int(roll)}",
                "type": "LIVE",
                "member_load_global_N_per_m": global_load,
            })
            result = solve_load_case(assembly, case, {"A": [True] * 6})
            diagram = recover_member_force_diagrams(
                model, assembly, result, case, stations=61
            )[0]

            section = assembly["element_data"][0]["section_properties"]
            area = float(section["area_m2"])
            iy = float(section["Iy_m4"])
            iz = float(section["Iz_m4"])
            cy = float(profile["section_width_m"]) / 2.0
            cz = float(profile["section_depth_m"]) / 2.0
            n = np.asarray(diagram["N_N"], dtype=float)
            vy = np.asarray(diagram["Vy_N"], dtype=float)
            vz = np.asarray(diagram["Vz_N"], dtype=float)
            torque = np.asarray(diagram["T_Nm"], dtype=float)
            my = np.asarray(diagram["My_Nm"], dtype=float)
            mz = np.asarray(diagram["Mz_Nm"], dtype=float)

            expected_corners = np.column_stack((
                n / area + my * cz / iy + mz * cy / iz,
                n / area + my * cz / iy - mz * cy / iz,
                n / area - my * cz / iy + mz * cy / iz,
                n / area - my * cz / iy - mz * cy / iz,
            ))
            shear_area_y = 2.0 * profile["wall_thickness_m"] * (
                profile["section_depth_m"] - 2.0 * profile["wall_thickness_m"]
            )
            shear_area_z = 2.0 * profile["wall_thickness_m"] * (
                profile["section_width_m"] - 2.0 * profile["wall_thickness_m"]
            )
            transverse_shear = 1.5 * np.maximum(
                np.abs(vy) / shear_area_y, np.abs(vz) / shear_area_z
            )
            median_area = (
                profile["section_width_m"] - profile["wall_thickness_m"]
            ) * (
                profile["section_depth_m"] - profile["wall_thickness_m"]
            )
            torsional_shear = np.abs(torque) / (
                2.0 * median_area * profile["wall_thickness_m"]
            )
            combined_shear = np.hypot(transverse_shear, torsional_shear)
            expected_vm_corners = np.sqrt(
                expected_corners**2 + 3.0 * combined_shear[:, None]**2
            )

            np.testing.assert_allclose(
                diagram["normal_stress_corner_Pa"], expected_corners,
                rtol=2e-12, atol=1e-8,
            )
            np.testing.assert_allclose(
                diagram["von_mises_corner_Pa"], expected_vm_corners,
                rtol=2e-12, atol=1e-8,
            )
            np.testing.assert_allclose(
                diagram["max_abs_normal_stress_Pa"],
                np.max(np.abs(expected_corners), axis=1),
                rtol=2e-12, atol=1e-8,
            )
            np.testing.assert_allclose(
                diagram["max_von_mises_Pa"],
                np.max(expected_vm_corners, axis=1),
                rtol=2e-12, atol=1e-8,
            )
            self.assertGreater(float(np.max(np.abs(my))), 0.0)
            self.assertGreater(float(np.max(np.abs(mz))), 0.0)
            self.assertTrue(np.all(np.isfinite(expected_vm_corners)))
            self.assertLess(result["global_equilibrium"]["force_residual_N"], 1e-5)
            self.assertLess(result["global_equilibrium"]["moment_residual_Nm"], 1e-4)
            self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")
            observed_corner_stresses.append(expected_corners)

        self.assertFalse(np.allclose(
            observed_corner_stresses[0], observed_corner_stresses[1],
            rtol=1e-7, atol=1e-5,
        ))


    def test_circular_pipe_recovered_global_section_actions_are_invariant_to_member_end_reversal(self):
        # Local section axes and the positive cut-face convention reverse with
        # the member direction. Compare global section resultants at the same
        # physical locations after reversing both station order and cut-face sign.
        joints = [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": -10.0},
            {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
        ]
        profile = {
            "profile_id": "PIPE_REVERSAL", "section_shape": "PIPE",
            "outer_diameter_m": 0.4, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0, "density_kg_m3": 7850.0,
        }
        global_q = [120.0, -80.0, 45.0]
        recovered = []
        for start_joint, end_joint in (("A", "B"), ("B", "A")):
            model = {
                "schema_version": "2.1", "joints": joints,
                "members": [{
                    "member_id": "PIPE", "start_joint": start_joint,
                    "end_joint": end_joint, "profile_id": "PIPE_REVERSAL",
                    "local_y_reference": "GLOBAL_X",
                }],
                "profile_catalog": [profile],
            }
            assembly = assemble_global_stiffness(model)
            case = build_load_case(model, assembly, {
                "case_id": "PIPE_REVERSAL_LIVE", "type": "LIVE",
                "member_load_global_N_per_m": global_q,
            })
            result = solve_load_case(assembly, case, {"A": [True] * 6})
            diagram = recover_member_force_diagrams(
                model, assembly, result, case, stations=81
            )[0]
            rotation = assembly["element_data"][0]["rotation_local_from_global"]
            local_forces = np.column_stack((
                diagram["N_N"], diagram["Vy_N"], diagram["Vz_N"],
            ))
            local_moments = np.column_stack((
                diagram["T_Nm"], diagram["My_Nm"], diagram["Mz_Nm"],
            ))
            global_forces = (rotation.T @ local_forces.T).T
            global_moments = (rotation.T @ local_moments.T).T
            recovered.append((global_forces, global_moments, diagram))

        # The two diagrams traverse the same physical member in opposite
        # directions, so corresponding cut-face resultants have opposite signs.
        np.testing.assert_allclose(
            recovered[0][0], -recovered[1][0][::-1],
            rtol=2e-9, atol=2e-6,
            err_msg="Global section forces changed under member-end reversal.",
        )
        np.testing.assert_allclose(
            recovered[0][1], -recovered[1][1][::-1],
            rtol=2e-9, atol=2e-5,
            err_msg="Global section moments changed under member-end reversal.",
        )
        for forces, moments, diagram in recovered:
            self.assertEqual(len(diagram["x_over_L"]), 81)
            self.assertTrue(np.all(np.isfinite(forces)))
            self.assertTrue(np.all(np.isfinite(moments)))
            self.assertEqual(diagram["engineering_status"], "REVIEW REQUIRED")


if __name__=="__main__":
    unittest.main()

