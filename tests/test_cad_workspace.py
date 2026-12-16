import unittest

from engineering_validation.geometry.cad_workspace import add_node, connect_nodes, delete_node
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

    def test_unused_node_can_be_deleted(self):
        joints, a = add_node([], 1, 2, 3)
        self.assertEqual(delete_node(joints, [], a), [])


if __name__ == "__main__":
    unittest.main()
