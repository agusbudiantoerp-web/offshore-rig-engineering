import unittest
import numpy as np

from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_geometric_stiffness_assembly import (
    assemble_global_geometric_stiffness,
)


def _model():
    return {
        "joints": [
            {"joint_id": "A", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "B", "x_m": 3.0, "y_m": 4.0, "z_m": 0.0},
            {"joint_id": "C", "x_m": 3.0, "y_m": 4.0, "z_m": 2.0},
        ],
        "members": [
            {"member_id": "AB", "start_joint": "A", "end_joint": "B",
             "profile_id": "P", "local_y_reference": "GLOBAL_Z"},
            {"member_id": "BC", "start_joint": "B", "end_joint": "C",
             "profile_id": "P", "local_y_reference": "GLOBAL_X"},
        ],
        "profile_catalog": [{
            "profile_id": "P", "section_shape": "PIPE",
            "outer_diameter_m": 0.5, "wall_thickness_m": 0.02,
            "elastic_modulus_mpa": 200000.0,
        }],
    }


class GlobalGeometricStiffnessAssemblyTests(unittest.TestCase):
    def setUp(self):
        self.elastic = assemble_global_stiffness(_model())

    def test_zero_axial_forces_produce_zero_global_geometric_matrix(self):
        result = assemble_global_geometric_stiffness(
            self.elastic, {"AB": 0.0, "BC": 0.0}
        )
        np.testing.assert_array_equal(
            result["K_geometric_global_N_per_m"],
            np.zeros_like(self.elastic["K_global_N_per_m"]),
        )
        np.testing.assert_allclose(
            result["K_tangent_global_N_per_m"],
            self.elastic["K_global_N_per_m"],
        )
        self.assertFalse(result["equilibrium_iteration_performed"])

    def test_member_matrices_are_assembled_to_correct_global_dofs(self):
        result = assemble_global_geometric_stiffness(
            self.elastic, {"AB": -1.0e6, "BC": 2.5e5}
        )
        expected = np.zeros_like(self.elastic["K_global_N_per_m"])
        for item in self.elastic["element_data"]:
            from engineering_validation.geometry.fem_geometric_stiffness import (
                frame_element_geometric_stiffness_3d,
                transform_frame_geometric_stiffness_3d,
            )
            local = frame_element_geometric_stiffness_3d(
                item["length_m"], {"AB": -1.0e6, "BC": 2.5e5}[item["member_id"]]
            )
            global_matrix = transform_frame_geometric_stiffness_3d(
                local, item["rotation_local_from_global"]
            )
            expected[np.ix_(item["dofs"], item["dofs"])] += global_matrix
        np.testing.assert_allclose(
            result["K_geometric_global_N_per_m"], expected,
            rtol=1e-13, atol=1e-8,
        )
        np.testing.assert_allclose(
            result["K_geometric_global_N_per_m"],
            result["K_geometric_global_N_per_m"].T, atol=1e-8,
        )
        self.assertEqual(result["member_count"], 2)
        self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")

    def test_axial_force_sign_and_scaling_are_preserved(self):
        compression = assemble_global_geometric_stiffness(
            self.elastic, {"AB": -1.0e6, "BC": 0.0}
        )["K_geometric_global_N_per_m"]
        tension = assemble_global_geometric_stiffness(
            self.elastic, {"AB": 1.0e6, "BC": 0.0}
        )["K_geometric_global_N_per_m"]
        doubled = assemble_global_geometric_stiffness(
            self.elastic, {"AB": -2.0e6, "BC": 0.0}
        )["K_geometric_global_N_per_m"]
        np.testing.assert_allclose(compression, -tension, atol=1e-8)
        np.testing.assert_allclose(doubled, 2.0*compression, rtol=1e-13, atol=1e-8)

    def test_elastic_baseline_is_not_mutated(self):
        before = self.elastic["K_global_N_per_m"].copy()
        assemble_global_geometric_stiffness(self.elastic, {"AB": -1.0e6, "BC": 0.0})
        np.testing.assert_array_equal(self.elastic["K_global_N_per_m"], before)

    def test_missing_extra_and_invalid_axial_force_inputs_are_rejected(self):
        for forces in (
            {"AB": -1.0},
            {"AB": -1.0, "BC": 0.0, "EXTRA": 1.0},
            {"AB": float("nan"), "BC": 0.0},
            {"AB": -1.0, "BC": float("inf")},
        ):
            with self.subTest(forces=forces):
                with self.assertRaises(ValueError):
                    assemble_global_geometric_stiffness(self.elastic, forces)

    def test_invalid_assembly_metadata_is_rejected(self):
        invalid = dict(self.elastic)
        invalid["dof_count"] = 5
        with self.assertRaises(ValueError):
            assemble_global_geometric_stiffness(invalid, {"AB": 0.0, "BC": 0.0})

        invalid = dict(self.elastic)
        invalid["element_data"] = [dict(self.elastic["element_data"][0], dofs=[0]*12)]
        with self.assertRaises(ValueError):
            assemble_global_geometric_stiffness(invalid, {"AB": 0.0})



class GlobalBeamColumnResponseBenchmarkTests(unittest.TestCase):
    @staticmethod
    def _cantilever_model(element_count):
        joints = [
            {"joint_id": f"N{i}", "x_m": 3.0*i/element_count, "y_m": 0.0, "z_m": 0.0}
            for i in range(element_count + 1)
        ]
        members = [
            {"member_id": f"M{i}", "start_joint": f"N{i}", "end_joint": f"N{i+1}",
             "profile_id": "P", "local_y_reference": "GLOBAL_Z"}
            for i in range(element_count)
        ]
        return {
            "joints": joints, "members": members,
            "profile_catalog": [{
                "profile_id": "P", "section_shape": "PIPE",
                "outer_diameter_m": 0.5, "wall_thickness_m": 0.02,
                "elastic_modulus_mpa": 200000.0,
            }],
        }

    @classmethod
    def _solve_cantilever(cls, element_count, compression_ratio):
        from engineering_validation.geometry.fem_frame import solve_displacements
        from engineering_validation.geometry.fem_geometric_stiffness_assembly import (
            assemble_global_geometric_stiffness,
        )
        from engineering_validation.geometry.fem_frame import section_properties
        model = cls._cantilever_model(element_count)
        elastic = assemble_global_stiffness(model)
        props = section_properties(model["profile_catalog"][0])
        E, L = 200.0e9, 3.0
        pcr = np.pi**2 * E * props["Iz_m4"] / (4.0 * L**2)
        force = -compression_ratio * pcr
        geometric = assemble_global_geometric_stiffness(
            elastic, {f"M{i}": force for i in range(element_count)}
        )
        tangent = dict(elastic)
        tangent["K_global_N_per_m"] = geometric["K_tangent_global_N_per_m"]
        result = solve_displacements(
            tangent, {f"N{element_count}": [0.0, 1000.0, 0.0, 0.0, 0.0, 0.0]},
            {"N0": [True]*6},
        )
        tip = result["joint_displacements"][f"N{element_count}"]
        return abs(tip[1]), result["free_equilibrium_residual_ratio"], geometric

    def test_global_3d_cantilever_tangent_response_refines_toward_exact_solution(self):
        from engineering_validation.geometry.fem_frame import section_properties
        props = section_properties({
            "section_shape": "PIPE", "outer_diameter_m": 0.5,
            "wall_thickness_m": 0.02,
        })
        E, L, Q = 200.0e9, 3.0, 1000.0
        pcr = np.pi**2 * E * props["Iz_m4"] / (4.0 * L**2)
        ratio, P = 0.5, 0.5 * pcr
        k = np.sqrt(P/(E*props["Iz_m4"]))
        exact = Q/P * (np.tan(k*L)/k - L)
        rows = []
        for count in (1, 2, 4, 8):
            value, residual, result = self._solve_cantilever(count, ratio)
            rows.append(value)
            self.assertLess(residual, 1e-8)
            self.assertEqual(result["engineering_status"], "REVIEW REQUIRED")
        errors = [abs(value-exact)/exact for value in rows]
        self.assertTrue(all(b < a for a, b in zip(errors, errors[1:])))
        self.assertLess(errors[-1], 2e-3)

    def test_global_geometric_matrix_is_covariant_under_global_z_rotation(self):
        angle = np.deg2rad(37.0)
        Q = np.array([[np.cos(angle), -np.sin(angle), 0.0],
                      [np.sin(angle), np.cos(angle), 0.0],
                      [0.0, 0.0, 1.0]])
        original = self._cantilever_model(1)
        rotated = {
            "joints": [
                dict(j, **dict(zip(("x_m", "y_m", "z_m"),
                    (Q @ np.array([j["x_m"], j["y_m"], j["z_m"]])).tolist())))
                for j in original["joints"]
            ],
            "members": original["members"],
            "profile_catalog": original["profile_catalog"],
        }
        a, b = assemble_global_stiffness(original), assemble_global_stiffness(rotated)
        from engineering_validation.geometry.fem_geometric_stiffness_assembly import (
            assemble_global_geometric_stiffness,
        )
        ka = assemble_global_geometric_stiffness(a, {"M0": -2.0e5})[
            "K_geometric_global_N_per_m"
        ]
        kb = assemble_global_geometric_stiffness(b, {"M0": -2.0e5})[
            "K_geometric_global_N_per_m"
        ]
        G = np.zeros((12, 12))
        for offset in (0, 3, 6, 9):
            G[offset:offset+3, offset:offset+3] = Q
        np.testing.assert_allclose(kb, G @ ka @ G.T, rtol=1e-12, atol=1e-8)


if __name__ == "__main__":
    unittest.main()


class MultiMemberGlobalGeometricCovarianceTests(unittest.TestCase):
    @staticmethod
    def _space_frame(rotation=None):
        coordinates = {
            "A": np.array([0.0, 0.0, 0.0]),
            "B": np.array([3.0, 0.0, 0.0]),
            "C": np.array([3.0, 4.0, 2.0]),
        }
        if rotation is not None:
            coordinates = {key: rotation @ value for key, value in coordinates.items()}
        return {
            "joints": [
                {"joint_id": key, "x_m": float(value[0]),
                 "y_m": float(value[1]), "z_m": float(value[2])}
                for key, value in coordinates.items()
            ],
            "members": [
                {"member_id": "AB", "start_joint": "A", "end_joint": "B",
                 "profile_id": "P", "local_y_reference": "GLOBAL_Z"},
                {"member_id": "BC", "start_joint": "B", "end_joint": "C",
                 "profile_id": "P", "local_y_reference": "GLOBAL_Z"},
                {"member_id": "AC", "start_joint": "A", "end_joint": "C",
                 "profile_id": "P", "local_y_reference": "GLOBAL_Z"},
            ],
            "profile_catalog": [{
                "profile_id": "P", "section_shape": "PIPE",
                "outer_diameter_m": 0.5, "wall_thickness_m": 0.02,
                "elastic_modulus_mpa": 200000.0,
            }],
        }

    def test_three_member_space_frame_is_covariant_under_global_z_rotation(self):
        angle = np.deg2rad(37.0)
        rotation = np.array([
            [np.cos(angle), -np.sin(angle), 0.0],
            [np.sin(angle), np.cos(angle), 0.0],
            [0.0, 0.0, 1.0],
        ])
        axial = {"AB": -2.0e5, "BC": -1.5e5, "AC": 8.0e4}
        base_assembly = assemble_global_stiffness(self._space_frame())
        rotated_assembly = assemble_global_stiffness(self._space_frame(rotation))
        base = assemble_global_geometric_stiffness(
            base_assembly, axial
        )["K_geometric_global_N_per_m"]
        rotated = assemble_global_geometric_stiffness(
            rotated_assembly, axial
        )["K_geometric_global_N_per_m"]

        transform = np.zeros((18, 18))
        for node in range(3):
            offset = 6 * node
            transform[offset:offset+3, offset:offset+3] = rotation
            transform[offset+3:offset+6, offset+3:offset+6] = rotation
        np.testing.assert_allclose(
            rotated, transform @ base @ transform.T,
            rtol=2e-12, atol=1e-7,
        )
        self.assertEqual(base_assembly["dof_count"], 18)
        self.assertEqual(len(base_assembly["element_data"]), 3)

    def test_shared_joint_geometric_contributions_superpose_without_baseline_mutation(self):
        assembly = assemble_global_stiffness(self._space_frame())
        original_elastic = assembly["K_global_N_per_m"].copy()
        forces = {"AB": -2.0e5, "BC": -1.5e5, "AC": 8.0e4}
        combined = assemble_global_geometric_stiffness(
            assembly, forces
        )["K_geometric_global_N_per_m"]
        separate = np.zeros_like(combined)
        for element in assembly["element_data"]:
            member_id = element["member_id"]
            one_member_assembly = dict(assembly)
            one_member_assembly["element_data"] = [element]
            one = assemble_global_geometric_stiffness(
                one_member_assembly, {member_id: forces[member_id]}
            )["K_geometric_global_N_per_m"]
            separate += one
        np.testing.assert_allclose(combined, separate, rtol=1e-13, atol=1e-8)
        np.testing.assert_array_equal(assembly["K_global_N_per_m"], original_elastic)
