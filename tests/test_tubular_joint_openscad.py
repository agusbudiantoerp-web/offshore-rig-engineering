import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import trimesh

from engineering_validation.benchmarks.tubular_joint_solid import build_watertight_tubular_joint


class OpenSCADReferenceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("openscad"), "OpenSCAD CLI is not installed")
    def test_independent_openscad_boolean_reference_matches_manifold_volume(self):
        members = [
            {"member_id": "LEG-01", "kind": "LEG",
             "start_xyz_m": (0, 0, -4), "end_xyz_m": (0, 0, 0),
             "diameter_m": 2.0, "wall_thickness_m": 0.08},
            {"member_id": "BRACE-01", "kind": "DIAGONAL",
             "start_xyz_m": (0, 0, 0), "end_xyz_m": (4, 0, 0),
             "diameter_m": 0.8, "wall_thickness_m": 0.04},
        ]
        result = build_watertight_tubular_joint(
            (0, 0, 0), members, bevel_angle_deg=35.0,
            circumferential_sections=128, root_face_m=0.002, root_gap_m=0.003,
        )
        expected = next(
            item for item in result["member_solids"]
            if item["member_id"] == "BRACE-01"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            scad_path = Path(temp_dir) / "reference.scad"
            stl_path = Path(temp_dir) / "reference.stl"
            scad_path.write_text(result["openscad_reference_scad"], encoding="utf-8")
            completed = subprocess.run(
                ["openscad", "-o", str(stl_path), str(scad_path)],
                capture_output=True, text=True, timeout=180,
            )
            self.assertEqual(
                completed.returncode, 0,
                msg=f"OpenSCAD failed:\\n{completed.stdout}\\n{completed.stderr}",
            )
            self.assertTrue(stl_path.exists(), msg=completed.stderr)
            cad_mesh = trimesh.load(stl_path, force="mesh")
            self.assertTrue(cad_mesh.is_watertight)
            self.assertGreater(float(cad_mesh.volume), 0.0)
            relative_volume_error = abs(
                float(cad_mesh.volume) - expected["volume_m3"]
            ) / expected["volume_m3"]
            self.assertLessEqual(relative_volume_error, 0.03)


if __name__ == "__main__":
    unittest.main()
