import unittest

from engineering_validation.geometry.cad_workspace import add_node, connect_nodes, delete_node, delete_node_and_connected_elements, resolve_plotly_click_target
from engineering_validation.geometry.geometry_register import validate_geometry


class CADWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.profile = {"section_shape":"PIPE","outer_diameter_m":1.2,
                        "wall_thickness_m":0.04,"material":"S355"}

    def test_add_and_connect_nodes_produces_valid_geometry(self):
        joints, a = add_node([], 0, 0, 0)
        joints, b = add_node(joints, 0, 0, 8)
        members, eid = connect_nodes(joints, [], a, b, self.profile)
        report = validate_geometry(joints, members)
        self.assertTrue(report["valid"], report["issues"])
        self.assertEqual(eid, "E_MAN_001")

    def test_duplicate_coordinate_and_zero_length_are_rejected(self):
        joints, a = add_node([], 0, 0, 0)
        with self.assertRaises(ValueError):
            add_node(joints, 0, 0, 0)
        with self.assertRaises(ValueError):
            connect_nodes(joints, [], a, a, self.profile)

    def test_duplicate_element_and_node_in_use_protected(self):
        joints, a = add_node([], 0, 0, 0)
        joints, b = add_node(joints, 0, 0, 5)
        members, _ = connect_nodes(joints, [], a, b, self.profile)
        with self.assertRaises(ValueError):
            connect_nodes(joints, members, b, a, self.profile)
        with self.assertRaises(ValueError):
            delete_node(joints, members, a)

    def test_plotly_event_indices_recover_z_and_entity_identity(self):
        joints = [
            {"joint_id": "J1", "x_m": 0.0, "y_m": 0.0, "z_m": 0.0},
            {"joint_id": "J2", "x_m": 0.0, "y_m": 0.0, "z_m": 8.0},
        ]
        snap_points = [(0.0, 0.0, 0.0), (0.0, 0.0, 8.0)]
        # Minimal chart payloads may only contain x/y and curve/point indices;
        # z and customdata are intentionally absent from this fixture.
        place = resolve_plotly_click_target(
            {"curve_number": 0, "point_number": 1, "point_index": 1, "x": 0.0, "y": 0.0},
            "Place node", [], joints, snap_points,
        )
        self.assertEqual(place, {"kind": "snap_node", "xyz": (0.0, 0.0, 8.0)})
        connect = resolve_plotly_click_target(
            {"curveNumber": 0, "pointNumber": 1, "x": 0.0, "y": 0.0},
            "Connect elements", [], joints, [],
        )
        self.assertEqual(connect, {"kind": "node", "joint_id": "J2"})
        delete_target = resolve_plotly_click_target(
            {"curveNumber": 0, "pointNumber": 0},
            "Delete node", [], joints, [],
        )
        self.assertEqual(delete_target, {"kind": "node", "joint_id": "J1"})
        select_member = resolve_plotly_click_target(
            {"curve_number": 1, "point_number": 0, "point_index": 0},
            "Select / inspect", ["E1", "E2"], joints, [],
        )
        self.assertEqual(select_member, {"kind": "member", "member_id": "E2"})

    def test_unused_node_can_be_deleted(self):
        joints, a = add_node([], 1, 2, 3)
        self.assertEqual(delete_node(joints, [], a), [])

    def test_node_deletion_requires_explicit_connected_element_confirmation(self):
        joints, a = add_node([], 0, 0, 0)
        joints, b = add_node(joints, 0, 0, 5)
        members, eid = connect_nodes(joints, [], a, b, self.profile)
        with self.assertRaisesRegex(ValueError, "Enable the explicit connected-element deletion option"):
            delete_node_and_connected_elements(joints, members, a)
        remaining_joints, remaining_members, removed = delete_node_and_connected_elements(
            joints, members, a, delete_connected_elements=True
        )
        self.assertEqual([row["joint_id"] for row in remaining_joints], [b])
        self.assertEqual(remaining_members, [])
        self.assertEqual(removed, [eid])

    def test_delete_node_without_incident_elements_preserves_other_elements(self):
        joints, a = add_node([], 0, 0, 0)
        joints, b = add_node(joints, 0, 0, 5)
        joints, c = add_node(joints, 5, 0, 5)
        members, eid = connect_nodes(joints, [], b, c, self.profile)
        remaining_joints, remaining_members, removed = delete_node_and_connected_elements(
            joints, members, a
        )
        self.assertEqual(len(remaining_joints), 2)
        self.assertEqual([row["member_id"] for row in remaining_members], [eid])
        self.assertEqual(removed, [])


if __name__ == "__main__":
    unittest.main()
