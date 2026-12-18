import unittest
import xml.etree.ElementTree as ET

from engineering_validation.geometry.member_connection_detail_drawings import (
    build_connection_detail_readiness,
    generate_connection_review_svg,
    generate_member_detail_svg,
)


class MemberConnectionDetailDrawingTests(unittest.TestCase):
    def setUp(self):
        self.joints = [
            {"joint_id": "J1", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "J2", "x_m": 3.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "J3", "x_m": 3.0, "y_m": 4.0, "z_m": 0.0},
        ]
        self.profiles = [
            {"profile_id": "P1", "section_shape": "PIPE", "outer_diameter_m": 1.0,
             "wall_thickness_m": 0.04, "material_grade": "S355"}
        ]
        self.members = [
            {"member_id": "M1", "start_joint": "J1", "end_joint": "J2",
             "profile_id": "P1", "material_grade": "S355",
             "start_connection_type": "WELDED", "end_connection_type": "WELDED"},
            {"member_id": "M2", "start_joint": "J2", "end_joint": "J3",
             "profile_id": "P1", "material_grade": "S355",
             "start_connection_type": "WELDED", "end_connection_type": "WELDED"},
        ]

    def test_member_detail_uses_model_length_and_explicitly_excludes_cut_length(self):
        svg = generate_member_detail_svg(self.joints, self.members, "M1", self.profiles)
        ET.fromstring(svg)
        self.assertIn("CENTRELINE LENGTH 3.0000 m", svg)
        self.assertIn("NOT CUT LENGTH", svg)
        self.assertIn("OD 1.0000 m", svg)
        self.assertIn("NOT FOR FABRICATION", svg)
        self.assertNotIn("CUT LENGTH 3.0000", svg)

    def test_member_detail_rejects_missing_or_invalid_section_data(self):
        with self.assertRaisesRegex(ValueError, "Unknown member"):
            generate_member_detail_svg(self.joints, self.members, "MISSING", self.profiles)
        bad = [dict(row) for row in self.members]
        bad[0]["wall_thickness_m"] = 0.5
        with self.assertRaisesRegex(ValueError, "OD > 2t"):
            generate_member_detail_svg(self.joints, bad, "M1", self.profiles)

    def test_connection_gate_reports_topology_but_never_claims_surface_verification(self):
        result = build_connection_detail_readiness(self.joints, self.members, self.profiles)
        self.assertEqual(result["connection_count"], 1)
        self.assertFalse(result["surface_intersection_verified"])
        self.assertFalse(result["fabrication_detail_eligible"])
        joint = result["connections"][0]
        self.assertEqual(joint["joint_id"], "J2")
        self.assertEqual({row["member_id"] for row in joint["incident_members"]}, {"M1", "M2"})
        self.assertEqual(len(joint["blockers"]), 3)

    def test_connection_review_svg_is_schematic_and_never_fabrication_detail(self):
        svg = generate_connection_review_svg(self.joints, self.members, "J2", self.profiles)
        ET.fromstring(svg)
        self.assertIn("CONNECTION REVIEW SCHEMATIC", svg)
        self.assertIn("GEOMETRY GATE: BLOCKED", svg)
        self.assertIn("NOT A FABRICATION DETAIL", svg)
        self.assertIn("No cope / saddle / bevel / root gap", svg)
        with self.assertRaisesRegex(ValueError, "not a multi-member"):
            generate_connection_review_svg(self.joints, self.members, "J1", self.profiles)


if __name__ == "__main__":
    unittest.main()
