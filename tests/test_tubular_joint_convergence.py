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
