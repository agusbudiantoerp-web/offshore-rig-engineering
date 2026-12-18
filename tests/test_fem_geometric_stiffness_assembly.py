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


if __name__ == "__main__":
    unittest.main()
