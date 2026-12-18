import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import trimesh
import numpy as np
from scipy.spatial import cKDTree

from engineering_validation.benchmarks.tubular_joint_solid import build_watertight_tubular_joint
from engineering_validation.geometry.tubular_joint_geometry import build_tubular_joint_geometry


class OpenSCADReferenceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("openscad"), "OpenSCAD CLI is not installed")
    def test_independent_openscad_boolean_reference_across_joint_types_and_angles(self):
        leg = {
            "member_id": "LEG-01", "kind": "LEG",
            "start_xyz_m": (0, 0, -5), "end_xyz_m": (0, 0, 0),
            "diameter_m": 2.0, "wall_thickness_m": 0.08,
        }
        configs = []
        for angle_deg in (30.0, 45.0, 60.0):
            alpha = __import__("math").radians(angle_deg)
            brace = {
                "member_id": "BRACE-01", "kind": "DIAGONAL",
                "start_xyz_m": (0, 0, 0),
                "end_xyz_m": (5.0 * __import__("math").sin(alpha), 0,
                              5.0 * __import__("math").cos(alpha)),
                "diameter_m": 0.8, "wall_thickness_m": 0.04,
            }
            configs.append((f"LEG-BRACE-{angle_deg:.0f}deg", [leg, brace], angle_deg))
            horizontal = {
                "member_id": "HORZ-01", "kind": "HORIZONTAL",
                "start_xyz_m": (0, 0, 0), "end_xyz_m": (0, 4, 0),
                "diameter_m": 0.6, "wall_thickness_m": 0.03,
            }
            configs.append((
                f"LEG-BRACE-HORIZONTAL-{angle_deg:.0f}deg",
                [leg, brace, horizontal], angle_deg,
            ))

        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            for label, members, angle_deg in configs:
                result = build_watertight_tubular_joint(
                    (0, 0, 0), members, bevel_angle_deg=35.0,
                    circumferential_sections=128, root_face_m=0.002,
                    root_gap_m=0.003,
                )
                expected_parts = [
                    trimesh.Trimesh(
                        vertices=item["vertices_xyz_m"],
                        faces=item["faces"],
                        process=False,
                    )
                    for item in result["member_solids"]
                    if item["trimmed_against_chord"]
                ]
                expected_mesh = trimesh.util.concatenate(expected_parts)
                expected_volume = float(expected_mesh.volume)
                scad_path = temp / f"{label}.scad"
                stl_path = temp / f"{label}.stl"
                scad_path.write_text(
                    result["openscad_reference_scad"], encoding="utf-8"
                )
                env = os.environ.copy()
                env["QT_QPA_PLATFORM"] = "offscreen"
                completed = subprocess.run(
                    ["openscad", "-o", str(stl_path), str(scad_path)],
                    capture_output=True, text=True, timeout=180, env=env,
                )
                self.assertEqual(
                    completed.returncode, 0,
                    msg=f"{label}: OpenSCAD failed:\\n{completed.stdout}\\n{completed.stderr}",
                )
                self.assertTrue(stl_path.exists(), msg=f"{label}: {completed.stderr}")
                cad_mesh = trimesh.load(stl_path, force="mesh")
                self.assertTrue(cad_mesh.is_watertight, msg=label)
                self.assertGreater(float(cad_mesh.volume), 0.0, msg=label)
                relative_volume_error = abs(
                    float(cad_mesh.volume) - expected_volume
                ) / expected_volume
                self.assertLessEqual(
                    relative_volume_error, 0.03,
                    msg=f"{label}: relative volume error={relative_volume_error:.4%}",
                )
                relative_area_error = abs(
                    float(cad_mesh.area) - float(expected_mesh.area)
                ) / float(expected_mesh.area)
                self.assertLessEqual(
                    relative_area_error, 0.05,
                    msg=f"{label}: relative surface-area error={relative_area_error:.4%}",
                )
                cad_to_manifold = cKDTree(expected_mesh.vertices).query(
                    cad_mesh.vertices, k=1
                )[0]
                manifold_to_cad = cKDTree(cad_mesh.vertices).query(
                    expected_mesh.vertices, k=1
                )[0]
                vertex_cloud_p95_m = max(
                    float(np.percentile(cad_to_manifold, 95)),
                    float(np.percentile(manifold_to_cad, 95)),
                )
                branch_od = min(
                    member["diameter_m"] for member in members
                    if member["kind"] != "LEG"
                )
                vertex_cloud_tolerance_m = max(0.01 * branch_od, 0.001)
                self.assertLessEqual(
                    vertex_cloud_p95_m, vertex_cloud_tolerance_m,
                    msg=(
                        f"{label}: bidirectional vertex-cloud p95 deviation "
                        f"{vertex_cloud_p95_m:.6g} m exceeds "
                        f"{vertex_cloud_tolerance_m:.6g} m"
                    ),
                )


    def test_offset_solid_builder_rejects_bevel_and_unknown_member_offsets(self):
        members = [
            {"member_id": "LEG-01", "kind": "LEG",
             "start_xyz_m": (0, 0, -5), "end_xyz_m": (0, 0, 0),
             "diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"member_id": "BRACE-01", "kind": "BRACE",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (3, 0, 4),
             "diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        with self.assertRaisesRegex(ValueError, "Bevel preparation is disabled"):
            build_watertight_tubular_joint(
                (0, 0, 0), members, joint_end_offsets_m={"BRACE-01": (0, 0.1, 0)}
            )
        with self.assertRaisesRegex(ValueError, "unknown members"):
            build_watertight_tubular_joint(
                (0, 0, 0), members, apply_bevel_preparation=False,
                joint_end_offsets_m={"NOT-A-MEMBER": (0, 0.1, 0)},
            )

    @unittest.skipUnless(shutil.which("openscad"), "OpenSCAD CLI is not installed")
    def test_offset_model_adapter_builds_eccentric_saddle_and_matches_openscad(self):
        joints = [
            {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "JLEG", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
            {"joint_id": "JBRACE", "x_m": 5.0 * np.sin(np.radians(45.0)),
             "y_m": 0.0, "z_m": 5.0 * np.cos(np.radians(45.0))},
        ]
        profiles = [
            {"profile_id": "LEG-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"profile_id": "BRACE-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        members = [
            {"member_id": "LEG-01", "member_type": "LEG",
             "start_joint": "J0", "end_joint": "JLEG", "profile_id": "LEG-PIPE"},
            {"member_id": "BRACE-01", "member_type": "BRACE",
             "start_joint": "J0", "end_joint": "JBRACE", "profile_id": "BRACE-PIPE"},
        ]
        offsets = {"BRACE-01": (0.0, 0.12, 0.0)}
        result = build_tubular_joint_geometry(
            joints, members, profiles, "J0", samples=720,
            build_solids=True, circumferential_sections=128,
            joint_end_offsets_m=offsets,
        )
        self.assertTrue(result["eccentric_or_offset_joint"])
        self.assertTrue(result["boolean_trimmed_solids_generated"])
        self.assertEqual(result["solid_geometry"]["joint_end_offsets_m"]["BRACE-01"], [0.0, 0.12, 0.0])
        self.assertFalse(result["bevel_preparation_applied"])
        self.assertEqual(result["solid_geometry"]["independent_bevel_checks"], [])
        branch = next(x for x in result["solid_geometry"]["member_solids"]
                      if x["member_id"] == "BRACE-01")
        self.assertTrue(branch["is_watertight"])
        self.assertTrue(branch["is_winding_consistent"])
        self.assertGreater(branch["volume_m3"], 0.0)
        self.assertEqual(result["solid_geometry"]["independent_saddle_checks"][0]["validation_status"], "PASS", msg=str(result["solid_geometry"]["independent_saddle_checks"][0]))
        self.assertIn("OFFSET SADDLE SOLID", result["geometry_validation_status"])

        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            scad_path, stl_path = temp / "offset_joint.scad", temp / "offset_joint.stl"
            scad_path.write_text(result["solid_geometry"]["openscad_reference_scad"], encoding="utf-8")
            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            completed = subprocess.run(
                ["openscad", "-o", str(stl_path), str(scad_path)],
                capture_output=True, text=True, timeout=180, env=env,
            )
            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            self.assertTrue(stl_path.exists())
            cad_mesh = trimesh.load(stl_path, force="mesh")
            self.assertTrue(cad_mesh.is_watertight)
            self.assertGreater(float(cad_mesh.volume), 0.0)
            relative_volume_error = abs(float(cad_mesh.volume) - branch["volume_m3"]) / branch["volume_m3"]
            self.assertLessEqual(relative_volume_error, 0.03)

    @unittest.skipUnless(shutil.which("openscad"), "OpenSCAD CLI is not installed")
    def test_offset_solid_reference_across_brace_angles_and_offset_axes(self):
        scenarios = (
            (30.0, (0.08, 0.0, 0.0)),
            (60.0, (0.0, 0.08, 0.0)),
            (120.0, (0.0, 0.0, 0.08)),
        )
        profiles = [
            {"profile_id": "LEG-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"profile_id": "BRACE-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            for angle_deg, offset in scenarios:
                with self.subTest(angle_deg=angle_deg, offset=offset):
                    angle = np.radians(angle_deg)
                    joints = [
                        {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
                        {"joint_id": "JLEG", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
                        {"joint_id": "JBRACE",
                         "x_m": 5.0 * np.sin(angle), "y_m": 0.0,
                         "z_m": 5.0 * np.cos(angle)},
                    ]
                    members = [
                        {"member_id": "LEG-01", "member_type": "LEG",
                         "start_joint": "J0", "end_joint": "JLEG",
                         "profile_id": "LEG-PIPE"},
                        {"member_id": "BRACE-01", "member_type": "BRACE",
                         "start_joint": "J0", "end_joint": "JBRACE",
                         "profile_id": "BRACE-PIPE"},
                    ]
                    result = build_tubular_joint_geometry(
                        joints, members, profiles, "J0", samples=720,
                        build_solids=True, circumferential_sections=128,
                        joint_end_offsets_m={"BRACE-01": offset},
                    )
                    self.assertTrue(result["eccentric_or_offset_joint"])
                    self.assertTrue(result["boolean_trimmed_solids_generated"])
                    self.assertEqual(
                        result["solid_geometry"]["joint_end_offsets_m"]["BRACE-01"],
                        list(offset),
                    )
                    self.assertEqual(
                        result["solid_geometry"]["independent_saddle_checks"][0]["validation_status"],
                        "PASS",
                    )
                    branch = next(
                        row for row in result["solid_geometry"]["member_solids"]
                        if row["member_id"] == "BRACE-01"
                    )
                    self.assertTrue(branch["is_watertight"])
                    self.assertTrue(branch["is_winding_consistent"])
                    self.assertGreater(branch["volume_m3"], 0.0)

                    scad_path = temp / f"offset_{int(angle_deg)}deg.scad"
                    stl_path = temp / f"offset_{int(angle_deg)}deg.stl"
                    scad_path.write_text(
                        result["solid_geometry"]["openscad_reference_scad"],
                        encoding="utf-8",
                    )
                    env = os.environ.copy()
                    env["QT_QPA_PLATFORM"] = "offscreen"
                    completed = subprocess.run(
                        ["openscad", "-o", str(stl_path), str(scad_path)],
                        capture_output=True, text=True, timeout=180, env=env,
                    )
                    self.assertEqual(completed.returncode, 0, msg=completed.stderr)
                    self.assertTrue(stl_path.exists())
                    cad_mesh = trimesh.load(stl_path, force="mesh")
                    self.assertTrue(cad_mesh.is_watertight)
                    self.assertGreater(float(cad_mesh.volume), 0.0)
                    relative_volume_error = abs(
                        float(cad_mesh.volume) - branch["volume_m3"]
                    ) / branch["volume_m3"]
                    self.assertLessEqual(relative_volume_error, 0.03)

    @unittest.skipUnless(shutil.which("openscad"), "OpenSCAD CLI is not installed")
    def test_model_adapter_builds_saddle_only_solid_and_matches_independent_openscad(self):
        joints = [
            {"joint_id": "J0", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "JLEG", "x_m": 0.0, "y_m": 0.0, "z_m": 5.0},
            {"joint_id": "JBRACE", "x_m": 5.0 * np.sin(np.radians(45.0)),
             "y_m": 0.0, "z_m": 5.0 * np.cos(np.radians(45.0))},
        ]
        profiles = [
            {"profile_id": "LEG-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"profile_id": "BRACE-PIPE", "section_shape": "PIPE",
             "outer_diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        members = [
            {"member_id": "LEG-01", "member_type": "LEG",
             "start_joint": "J0", "end_joint": "JLEG", "profile_id": "LEG-PIPE"},
            {"member_id": "BRACE-01", "member_type": "BRACE",
             "start_joint": "J0", "end_joint": "JBRACE", "profile_id": "BRACE-PIPE"},
        ]
        result = build_tubular_joint_geometry(
            joints, members, profiles, "J0", samples=720,
            build_solids=True, circumferential_sections=128,
        )
        self.assertTrue(result["surface_intersection_computed"])
        self.assertTrue(result["boolean_trimmed_solids_generated"])
        self.assertTrue(result["penetration_and_saddle_geometry_computed"])
        self.assertFalse(result["bevel_preparation_applied"])
        self.assertEqual(result["chord_member_id"], "LEG-01")
        pair = result["member_pairs"][0]
        self.assertGreater(pair["outer_outer_point_count"], 100)
        self.assertLess(pair["max_outer_outer_residual_m"], 1e-8)

        solid_result = result["solid_geometry"]
        self.assertFalse(solid_result["bevel_preparation_applied"])
        self.assertEqual(solid_result["independent_bevel_checks"], [])
        self.assertNotIn("polyhedron(", solid_result["openscad_reference_scad"])
        self.assertIn("SADDLE_GEOMETRY_CHECKS_PASS", solid_result["geometry_validation_status"])
        branch = next(x for x in solid_result["member_solids"]
                      if x["member_id"] == "BRACE-01")
        self.assertTrue(branch["is_watertight"])
        self.assertTrue(branch["is_winding_consistent"])
        self.assertGreater(branch["volume_m3"], 0.0)
        self.assertEqual(solid_result["independent_saddle_checks"][0]["validation_status"], "PASS")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            scad_path, stl_path = temp / "model_adapter.scad", temp / "model_adapter.stl"
            scad_path.write_text(solid_result["openscad_reference_scad"], encoding="utf-8")
            env = os.environ.copy()
            env["QT_QPA_PLATFORM"] = "offscreen"
            completed = subprocess.run(
                ["openscad", "-o", str(stl_path), str(scad_path)],
                capture_output=True, text=True, timeout=180, env=env,
            )
            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            self.assertTrue(stl_path.exists())
            cad_mesh = trimesh.load(stl_path, force="mesh")
            self.assertTrue(cad_mesh.is_watertight)
            relative_volume_error = abs(float(cad_mesh.volume) - branch["volume_m3"]) / branch["volume_m3"]
            self.assertLessEqual(relative_volume_error, 0.03)


if __name__ == "__main__":
    unittest.main()
