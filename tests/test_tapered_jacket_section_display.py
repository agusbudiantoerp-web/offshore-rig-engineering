"""Integration coverage for solid section previews on a complete tapered jacket."""
import math
import unittest

from engineering_validation.geometry.main_structure_model import build_template
from engineering_validation.geometry.member_assignment import apply_member_assignments
from engineering_validation.geometry.member_section_display import member_section_mesh


class TaperedJacketSectionDisplayTests(unittest.TestCase):
    @staticmethod
    def _assert_closed(mesh):
        counts = {}
        for a, b, c in zip(mesh["i"], mesh["j"], mesh["k"]):
            for edge in ((a, b), (b, c), (c, a)):
                key = tuple(sorted(edge))
                counts[key] = counts.get(key, 0) + 1
        if not counts or set(counts.values()) != {2}:
            raise AssertionError("Every display-mesh edge must belong to exactly two triangles.")

    def test_all_members_of_tapered_jacket_render_as_assigned_hollow_sections(self):
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)", bay_x_m=12.0, bay_y_m=10.0,
            top_bay_x_m=8.0, top_bay_y_m=6.0, height_m=24.0, bays_z=3,
            profile={"section_shape": "PIPE", "outer_diameter_m": 1.2,
                     "wall_thickness_m": 0.04, "material": "S355"},
        )
        profiles = [
            {"profile_id": "JACKET_CHS", "section_shape": "PIPE",
             "outer_diameter_m": 1.2, "wall_thickness_m": 0.04,
             "material_grade": "S355"},
            {"profile_id": "JACKET_RHS", "section_shape": "BOX",
             "section_width_m": 0.8, "section_depth_m": 0.6,
             "wall_thickness_m": 0.025, "material_grade": "S355"},
        ]
        for index, member in enumerate(members):
            member["profile_id"] = profiles[index % len(profiles)]["profile_id"]
            member["section_roll_deg"] = (index % 4) * 22.5
        assigned = apply_member_assignments(members, profiles)
        node_map = {joint["joint_id"]: joint for joint in joints}
        self.assertEqual(len(joints), 16)
        self.assertEqual(len(assigned), 40)
        rendered_shapes = set()
        for member in assigned:
            start = node_map[member["start_joint"]]
            end = node_map[member["end_joint"]]
            mesh = member_section_mesh(
                member,
                [start["x_m"], start["y_m"], start["z_m"]],
                [end["x_m"], end["y_m"], end["z_m"]],
            )
            self._assert_closed(mesh)
            self.assertGreater(mesh["length_m"], 0.0)
            self.assertTrue(all(math.isfinite(value) for value in mesh["x"] + mesh["y"] + mesh["z"]))
            self.assertEqual(mesh["section_shape"], member["section_shape"])
            rendered_shapes.add(mesh["section_shape"])
        self.assertEqual(rendered_shapes, {"PIPE", "BOX"})


if __name__ == "__main__":
    unittest.main()
