import unittest
from unittest.mock import patch

from engineering_validation.geometry.tubular_joint_convergence import (
    build_tubular_joint_mesh_convergence,
)


def fake_geometry(*args, circumferential_sections, **kwargs):
    scale = float(circumferential_sections)
    return {"solid_geometry": {
        "member_solids": [{
            "member_id": "BRACE-1", "volume_m3": 10.0 + 1.0 / scale,
            "surface_area_m2": 20.0 + 1.0 / scale,
            "is_watertight": True, "is_winding_consistent": True,
        }],
        "independent_saddle_checks": [{"validation_status": "PASS"}],
    }}


class TubularJointConvergenceTests(unittest.TestCase):
    @patch("engineering_validation.geometry.tubular_joint_convergence.build_tubular_joint_geometry",
           side_effect=fake_geometry)
    def test_convergence_reports_successive_volume_and_area_changes(self, builder):
        result = build_tubular_joint_mesh_convergence(
            [], [], [], "J0", resolutions=(48, 96, 192),
            volume_tolerance=0.01, area_tolerance=0.01,
        )
        self.assertEqual(builder.call_count, 3)
        self.assertTrue(result["topology_valid_all_resolutions"])
        self.assertTrue(result["independent_saddle_checks_pass_all_resolutions"])
        self.assertTrue(result["final_resolution_pair_converged"])
        self.assertEqual(result["mesh_convergence_status"], "PASS — NUMERICAL GEOMETRY GATE ONLY")
        self.assertFalse(result["fabrication_release_eligible"])
        final = result["runs"][-1]["successive_resolution_comparison"]["BRACE-1"]
        self.assertGreater(final["relative_volume_change"], 0.0)
        self.assertGreater(final["relative_surface_area_change"], 0.0)

    @patch("engineering_validation.geometry.tubular_joint_convergence.build_tubular_joint_geometry",
           side_effect=fake_geometry)
    def test_unconverged_final_pair_remains_review_required(self, _builder):
        result = build_tubular_joint_mesh_convergence(
            [], [], [], "J0", resolutions=(48, 96),
            volume_tolerance=1e-8, area_tolerance=1e-8,
        )
        self.assertFalse(result["final_resolution_pair_converged"])
        self.assertEqual(result["mesh_convergence_status"], "REVIEW REQUIRED")

    @patch("engineering_validation.geometry.tubular_joint_convergence.build_tubular_joint_geometry",
           side_effect=fake_geometry)
    def test_eccentric_offsets_are_forwarded_to_every_mesh_resolution(self, builder):
        offsets = {"BRACE-1": (0.12, -0.04, 0.08)}
        result = build_tubular_joint_mesh_convergence(
            [], [], [], "J0", resolutions=(48, 96),
            joint_end_offsets_m=offsets,
        )
        self.assertTrue(result["eccentric_or_offset_joint"])
        self.assertEqual(result["joint_end_offsets_m"], offsets)
        self.assertEqual(builder.call_count, 2)
        for call in builder.call_args_list:
            self.assertEqual(call.kwargs["joint_end_offsets_m"], offsets)

    def test_real_eccentric_joint_mesh_convergence_preserves_solid_topology(self):
        import numpy as np

        joints = [
            {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "JLEG", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
            {"joint_id": "JBRACE", "x_m": 5.0 / 2.0**0.5, "y_m": 0.0,
             "z_m": 5.0 / 2.0**0.5},
        ]
        members = [
            {"member_id": "LEG-01", "member_type": "LEG",
             "start_joint": "J0", "end_joint": "JLEG", "profile_id": "LEG-PIPE"},
            {"member_id": "BRACE-01", "member_type": "BRACE",
             "start_joint": "J0", "end_joint": "JBRACE", "profile_id": "BRACE-PIPE"},
        ]
        profiles = [
            {"profile_id": "LEG-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"profile_id": "BRACE-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        offsets = {"BRACE-01": (0.0, 0.06, 0.0)}
        result = build_tubular_joint_mesh_convergence(
            joints, members, profiles, "J0",
            resolutions=(48, 64), samples=360,
            joint_end_offsets_m=offsets,
        )

        self.assertTrue(result["eccentric_or_offset_joint"])
        self.assertEqual(result["joint_end_offsets_m"], offsets)
        self.assertEqual([row["circumferential_sections"] for row in result["runs"]],
                         [48, 64])
        self.assertTrue(result["topology_valid_all_resolutions"])
        self.assertTrue(result["independent_saddle_checks_pass_all_resolutions"])
        self.assertFalse(result["fabrication_release_eligible"])
        for run in result["runs"]:
            self.assertEqual(set(run["members"]), {"LEG-01", "BRACE-01"})
            self.assertTrue(all(row["topology_valid"] for row in run["members"].values()))
            self.assertTrue(run["independent_saddle_checks_pass"])
        self.assertIn(result["mesh_convergence_status"],
                      ("PASS — NUMERICAL GEOMETRY GATE ONLY", "REVIEW REQUIRED"))

    @patch("engineering_validation.geometry.tubular_joint_convergence.build_tubular_joint_geometry",
           side_effect=fake_geometry)
    def test_zero_offsets_are_reported_as_common_node(self, _builder):
        result = build_tubular_joint_mesh_convergence(
            [], [], [], "J0", resolutions=(48, 96),
            joint_end_offsets_m={"BRACE-1": (0.0, 0.0, 0.0)},
        )
        self.assertFalse(result["eccentric_or_offset_joint"])

    def test_invalid_resolution_sequences_are_rejected(self):
        for resolutions in ((96,), (96, 48), (48, 48), (16, 32)):
            with self.subTest(resolutions=resolutions):
                with self.assertRaises(ValueError):
                    build_tubular_joint_mesh_convergence([], [], [], "J0",
                                                         resolutions=resolutions)


if __name__ == "__main__":
    unittest.main()
