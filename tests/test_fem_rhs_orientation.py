import unittest

import numpy as np

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case


class RHSSectionRollBenchmarkTests(unittest.TestCase):
    def test_rhs_section_roll_swaps_strong_and_weak_axis_cantilever_response(self):
        # A vertical cantilever with an anisotropic RHS section is loaded
        # transversely. Rotating the section roll by 90 degrees must exchange
        # the local bending axes and match each axis' Euler-Bernoulli solution.
        length = 8.0
        q_global = np.array([120.0, 0.0, 0.0])
        profile = {
            "profile_id": "RHS_ROLL_BENCHMARK",
            "section_shape": "RHS",
            "section_width_m": 0.60,
            "section_depth_m": 0.30,
            "wall_thickness_m": 0.020,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        model_base = {
            "schema_version": "2.1",
            "joints": [
                {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
                {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": length},
            ],
            "members": [{
                "member_id": "RHS_CANTILEVER",
                "start_joint": "A",
                "end_joint": "B",
                "profile_id": profile["profile_id"],
                "local_y_reference": "GLOBAL_X",
            }],
            "profile_catalog": [profile],
        }

        responses = {}
        for roll_deg in (0.0, 90.0):
            with self.subTest(section_roll_deg=roll_deg):
                model = {
                    **model_base,
                    "members": [{
                        **model_base["members"][0],
                        "section_roll_deg": roll_deg,
                    }],
                }
                assembly = assemble_global_stiffness(model)
                element = assembly["element_data"][0]
                rotation = np.asarray(
                    element["rotation_local_from_global"], dtype=float
                )
                props = element["section_properties"]
                E = float(element["E_pa"])
                local_load = rotation @ q_global

                # Local-y translation bends about local z (Iz); local-z
                # translation bends about local y (Iy).
                expected_local_tip = np.array([
                    0.0,
                    local_load[1] * length**4 / (8.0 * E * props["Iz_m4"]),
                    local_load[2] * length**4 / (8.0 * E * props["Iy_m4"]),
                    0.0,
                    -local_load[2] * length**3 / (6.0 * E * props["Iy_m4"]),
                    local_load[1] * length**3 / (6.0 * E * props["Iz_m4"]),
                ])
                expected_global_tip = np.concatenate((
                    rotation.T @ expected_local_tip[:3],
                    rotation.T @ expected_local_tip[3:],
                ))

                case = build_load_case(model, assembly, {
                    "case_id": f"RHS_ROLL_{int(roll_deg)}",
                    "type": "LIVE",
                    "member_load_global_N_per_m": q_global.tolist(),
                })
                result = solve_load_case(
                    assembly, case, {"A": [True] * 6}
                )
                actual_tip = np.asarray(
                    result["joint_displacements"]["B"], dtype=float
                )
                np.testing.assert_allclose(
                    actual_tip, expected_global_tip,
                    rtol=2e-9, atol=1e-11,
                )
                self.assertLess(
                    result["global_equilibrium"]["force_residual_N"], 1e-5
                )
                self.assertLess(
                    result["global_equilibrium"]["moment_residual_Nm"], 1e-4
                )
                self.assertEqual(
                    result["engineering_status"], "REVIEW REQUIRED"
                )
                responses[roll_deg] = actual_tip

        # The 90-degree section roll must materially change the lateral
        # compliance because this RHS has unequal principal-axis inertias.
        self.assertGreater(
            abs(responses[0.0][0] - responses[90.0][0]), 1e-8
        )
        self.assertNotAlmostEqual(
            abs(responses[0.0][0]), abs(responses[90.0][0]), places=8
        )


    def test_reversing_global_distributed_load_reverses_linear_response(self):
        length = 8.0
        profile = {
            "profile_id": "RHS_LOAD_SIGN",
            "section_shape": "RHS",
            "section_width_m": 0.60,
            "section_depth_m": 0.30,
            "wall_thickness_m": 0.020,
            "elastic_modulus_mpa": 200000.0,
            "density_kg_m3": 7850.0,
        }
        model = {
            "schema_version": "2.1",
            "joints": [
                {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
                {"joint_id": "B", "x_m": 0.0, "y_m": 0.0, "z_m": length},
            ],
            "members": [{
                "member_id": "RHS_LOAD_SIGN",
                "start_joint": "A",
                "end_joint": "B",
                "profile_id": profile["profile_id"],
                "local_y_reference": "GLOBAL_X",
                "section_roll_deg": 23.0,
            }],
            "profile_catalog": [profile],
        }
        assembly = assemble_global_stiffness(model)
        load = np.array([120.0, -45.0, 30.0])
        results = []
        for sign in (1.0, -1.0):
            case = build_load_case(model, assembly, {
                "case_id": f"RHS_SIGN_{int(sign)}",
                "type": "LIVE",
                "member_load_global_N_per_m": (sign * load).tolist(),
            })
            results.append(
                solve_load_case(assembly, case, {"A": [True] * 6})
            )

        for jid in ("A", "B"):
            np.testing.assert_allclose(
                results[1]["joint_displacements"][jid],
                -np.asarray(results[0]["joint_displacements"][jid]),
                rtol=2e-9, atol=1e-11,
            )
            np.testing.assert_allclose(
                results[1]["support_reactions"][jid],
                -np.asarray(results[0]["support_reactions"][jid]),
                rtol=2e-9, atol=1e-7,
            )
        for result in results:
            self.assertLess(
                result["global_equilibrium"]["force_residual_N"], 1e-5
            )
            self.assertLess(
                result["global_equilibrium"]["moment_residual_Nm"], 1e-4
            )
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")


if __name__ == "__main__":
    unittest.main()
