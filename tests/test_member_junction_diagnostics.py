import unittest

from engineering_validation.geometry.member_junction_diagnostics import diagnose_member_junctions
from engineering_validation.geometry.main_structure_model import build_template


class MemberJunctionDiagnosticsTests(unittest.TestCase):
    def test_three_member_junction_reports_shared_node_and_pair_angles(self):
        joints = [
            {"joint_id": "J", "x_m": 0, "y_m": 0, "z_m": 0},
            {"joint_id": "L", "x_m": 0, "y_m": 0, "z_m": 4},
            {"joint_id": "B", "x_m": 3, "y_m": 0, "z_m": 2},
            {"joint_id": "H", "x_m": 0, "y_m": 2, "z_m": 0},
        ]
        members = [
            {"member_id": "LEG", "start_joint": "J", "end_joint": "L",
             "member_type": "LEG", "section_shape": "PIPE"},
            {"member_id": "BRACE", "start_joint": "J", "end_joint": "B",
             "member_type": "BRACE", "section_shape": "PIPE"},
            {"member_id": "HORIZ", "start_joint": "J", "end_joint": "H",
             "member_type": "HORIZONTAL", "section_shape": "BOX"},
        ]
        report = diagnose_member_junctions(joints, members)
        self.assertEqual(report["junction_count"], 1)
        junction = report["junctions"][0]
        self.assertEqual(junction["joint_id"], "J")
        self.assertEqual(junction["incident_count"], 3)
        self.assertEqual(set(junction["incident_member_ids"]), {"LEG", "BRACE", "HORIZ"})
        self.assertEqual(len(junction["member_pairs"]), 3)
        self.assertEqual(junction["assessment"], "SHARED_NODE_TOPOLOGY_ONLY")
        self.assertFalse(report["surface_intersection_checked"])
        self.assertFalse(report["fabrication_geometry_checked"])

    def test_tapered_jacket_reports_shared_node_topology(self):
        joints, members = build_template(
            "Fixed jacket (4-leg, tapered)", bay_x_m=12, bay_y_m=10,
            top_bay_x_m=8, top_bay_y_m=6, height_m=24, bays_z=3,
        )
        report = diagnose_member_junctions(joints, members)
        self.assertEqual(report["joint_count"], 16)
        self.assertEqual(report["member_count"], 40)
        self.assertGreater(report["junction_count"], 0)
        self.assertEqual(report["near_coincident_joint_pairs"], [])
        self.assertEqual(report["isolated_joint_ids"], [])

    def test_distinct_near_coincident_joint_ids_are_reported(self):
        joints = [
            {"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0},
            {"joint_id": "B", "x_m": 0.0000002, "y_m": 0, "z_m": 0},
        ]
        report = diagnose_member_junctions(joints, [])
        self.assertEqual(len(report["near_coincident_joint_pairs"]), 1)
        self.assertAlmostEqual(report["near_coincident_joint_pairs"][0]["distance_m"], 2e-7)
        self.assertEqual(report["isolated_joint_ids"], ["A", "B"])

    def test_invalid_connectivity_and_zero_length_are_rejected(self):
        joint = {"joint_id": "A", "x_m": 0, "y_m": 0, "z_m": 0}
        with self.assertRaises(ValueError):
            diagnose_member_junctions([joint], [
                {"member_id": "M", "start_joint": "A", "end_joint": "MISSING"}
            ])
        with self.assertRaises(ValueError):
            diagnose_member_junctions([joint], [
                {"member_id": "M", "start_joint": "A", "end_joint": "A"}
            ])

    def test_invalid_tolerance_is_rejected(self):
        with self.assertRaises(ValueError):
            diagnose_member_junctions([], [], coincident_tolerance_m=0)


if __name__ == "__main__":
    unittest.main()
