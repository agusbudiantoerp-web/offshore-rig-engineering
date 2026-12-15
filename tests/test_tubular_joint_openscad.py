import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import trimesh

from engineering_validation.benchmarks.tubular_joint_solid import build_watertight_tubular_joint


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
                expected_volume = sum(
                    item["volume_m3"] for item in result["member_solids"]
                    if item["trimmed_against_chord"]
                )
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


if __name__ == "__main__":
    unittest.main()
