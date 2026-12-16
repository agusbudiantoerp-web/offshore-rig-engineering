import copy
import json
import unittest
import numpy as np

from engineering_validation.geometry.cad_workspace import (
    add_node, connect_nodes, delete_node, delete_node_and_connected_elements,
    resolve_plotly_click_target, build_canonical_handoff,
)
from engineering_validation.geometry.main_structure_model import (
    build_template, serialize_canonical_model, deserialize_canonical_model,
    canonical_model_signature, invalidate_stale_fem_results,
)
from engineering_validation.geometry.member_assignment import (
    MATERIALS, infer_local_y_reference, update_member_assignment,
)
from engineering_validation.geometry.fem_frame import assemble_global_stiffness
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


    def _publishable_model(self, joints, members, source, metadata=None):
        profile = {
            "profile_id": "P_TEST", "section_shape": "PIPE",
            "outer_diameter_m": 1.2, "section_width_m": None,
            "section_depth_m": None, "wall_thickness_m": 0.04,
            "material_grade": "S355", **MATERIALS["S355"],
        }
        joint_map = {str(row["joint_id"]): row for row in joints}
        prepared = []
        for original in members:
            row = copy.deepcopy(original)
            row["profile_id"] = "P_TEST"
            row["material_grade"] = "S355"
            row["local_y_reference"] = infer_local_y_reference(
                [joint_map[row["start_joint"]][k] for k in ("x_m", "y_m", "z_m")],
                [joint_map[row["end_joint"]][k] for k in ("x_m", "y_m", "z_m")],
            )
            row.setdefault("section_roll_deg", 0.0)
            row["start_connection_type"] = "WELDED"
            row["end_connection_type"] = "WELDED"
            row["start_connection_id"] = "CONN_" + row["start_joint"]
            row["end_connection_id"] = "CONN_" + row["end_joint"]
            row["start_weld_leg_mm"] = 8.0
            row["end_weld_leg_mm"] = 8.0
            prepared.append(row)
        return build_canonical_handoff(joints, prepared, [profile], source, metadata)

    def test_canonical_json_round_trip_preserves_geometry_assignments_and_metadata(self):
        joints, a = add_node([], 0, 0, 0, "NODE_A")
        joints, b = add_node(joints, 0, 0, 8, "NODE_B")
        joints[0]["survey_metadata"] = {"source": "manual-survey", "revision": 3}
        members, mid = connect_nodes(joints, [], a, b, self.profile, "MEMBER_A", "LEG")
        model = self._publishable_model(joints, members, "MANUAL 3D CAD",
            {"project_id": "PROJECT-01", "discipline": "STRUCTURAL"})
        payload = serialize_canonical_model(model)
        restored = deserialize_canonical_model(payload)
        self.assertEqual(restored["joints"], model["joints"])
        self.assertEqual(restored["members"], model["members"])
        self.assertEqual(restored["profile_catalog"], model["profile_catalog"])
        self.assertEqual(restored["model_metadata"], model["model_metadata"])
        self.assertEqual(restored["joints"][0]["survey_metadata"], joints[0]["survey_metadata"])
        self.assertEqual(restored["members"][0]["start_joint"], "NODE_A")
        self.assertEqual(restored["members"][0]["end_joint"], "NODE_B")
        self.assertEqual(restored["members"][0]["profile_id"], "P_TEST")
        self.assertEqual(restored["members"][0]["material_properties"], model["members"][0]["material_properties"])
        self.assertEqual(restored["engineering_status"], "REVIEW REQUIRED")

    def test_canonical_json_import_rejects_invalid_geometry_or_schema(self):
        joints, a = add_node([], 0, 0, 0, "A")
        joints, b = add_node(joints, 0, 0, 4, "B")
        members, _ = connect_nodes(joints, [], a, b, self.profile, "M1")
        model = self._publishable_model(joints, members, "MANUAL")
        broken = copy.deepcopy(model)
        broken["members"][0]["end_joint"] = "MISSING"
        with self.assertRaisesRegex(ValueError, "geometry is invalid"):
            deserialize_canonical_model(json.dumps(broken))
        broken = copy.deepcopy(model)
        broken["schema_version"] = "99.0"
        with self.assertRaisesRegex(ValueError, "schema_version"):
            deserialize_canonical_model(json.dumps(broken))

    def test_manual_cad_and_template_build_identical_fem_stiffness_for_same_geometry(self):
        template_joints, template_members = build_template(
            "Portal frame", bay_x_m=8.0, bay_y_m=6.0, height_m=5.0,
            profile=self.profile,
        )
        manual_joints = []
        for row in template_joints:
            manual_joints, _ = add_node(
                manual_joints, row["x_m"], row["y_m"], row["z_m"], row["joint_id"]
            )
        manual_members = []
        for row in template_members:
            manual_members, _ = connect_nodes(
                manual_joints, manual_members, row["start_joint"], row["end_joint"],
                self.profile, row["member_id"], row.get("member_type", "MEMBER"),
            )
        template_model = self._publishable_model(
            template_joints, template_members, "TEMPLATE: Portal frame"
        )
        manual_model = self._publishable_model(
            manual_joints, manual_members, "MANUAL 3D CAD"
        )
        template_assembly = assemble_global_stiffness(template_model)
        manual_assembly = assemble_global_stiffness(manual_model)
        self.assertEqual(template_assembly["node_index"], manual_assembly["node_index"])
        self.assertEqual(
            [x["member_id"] for x in template_assembly["element_data"]],
            [x["member_id"] for x in manual_assembly["element_data"]],
        )
        np.testing.assert_allclose(
            template_assembly["K_global_N_per_m"],
            manual_assembly["K_global_N_per_m"], rtol=1e-12, atol=1e-6,
        )
        self.assertEqual(template_model["fem_handoff"], manual_model["fem_handoff"])


    def test_manual_cad_matches_fixed_jacket_4_leg_and_6_leg_fem_stiffness(self):
        for template_name in ("Fixed jacket (4-leg)", "Fixed jacket (6-leg)"):
            with self.subTest(template=template_name):
                template_joints, template_members = build_template(
                    template_name, bay_x_m=8.0, bay_y_m=6.0,
                    height_m=12.0, bays_z=2, profile=self.profile,
                )
                manual_joints = []
                for row in template_joints:
                    manual_joints, _ = add_node(
                        manual_joints, row["x_m"], row["y_m"], row["z_m"],
                        row["joint_id"],
                    )
                manual_members = []
                for row in template_members:
                    manual_members, _ = connect_nodes(
                        manual_joints, manual_members, row["start_joint"],
                        row["end_joint"], self.profile, row["member_id"],
                        row.get("member_type", "MEMBER"),
                    )
                template_model = self._publishable_model(
                    template_joints, template_members, "TEMPLATE: " + template_name,
                )
                manual_model = self._publishable_model(
                    manual_joints, manual_members, "MANUAL 3D CAD",
                )
                template_assembly = assemble_global_stiffness(template_model)
                manual_assembly = assemble_global_stiffness(manual_model)
                self.assertEqual(template_assembly["node_index"], manual_assembly["node_index"])
                self.assertEqual(
                    [r["member_id"] for r in template_assembly["element_data"]],
                    [r["member_id"] for r in manual_assembly["element_data"]],
                )
                np.testing.assert_allclose(
                    template_assembly["K_global_N_per_m"],
                    manual_assembly["K_global_N_per_m"],
                    rtol=1e-12, atol=1e-6,
                )

    def test_republish_after_geometry_and_assignment_edit_uses_latest_inputs(self):
        joints, a = add_node([], 0, 0, 0, "BASE_A")
        joints, b = add_node(joints, 0, 0, 8, "BASE_B")
        members, _ = connect_nodes(joints, [], a, b, self.profile, "LEG_A")
        first = self._publishable_model(joints, members, "MANUAL")
        edited_joints = copy.deepcopy(joints)
        edited_joints[1]["z_m"] = 10.0
        edited_members = copy.deepcopy(members)
        edited_members[0]["section_roll_deg"] = 15.0
        second = self._publishable_model(edited_joints, edited_members, "MANUAL")
        self.assertNotEqual(
            canonical_model_signature(first), canonical_model_signature(second)
        )
        self.assertEqual(second["joints"][1]["z_m"], 10.0)
        self.assertEqual(second["members"][0]["section_roll_deg"], 15.0)
        self.assertEqual(second["members"][0]["member_id"], "LEG_A")

    def test_stale_fem_results_are_invalidated_when_canonical_model_changes(self):
        state = {
            "s5_solved": [{"result": {"case_id": "DEAD_01"}}],
            "s5_assembly": {"K_global_N_per_m": np.eye(2)},
            "s5_signature_solved": "old-model-signature",
            "s5_combo": {"old": True},
            "s5_api_combo": {"old": True},
            "s5_api_member_check": {"old": True},
        }
        invalidated = invalidate_stale_fem_results(state, "new-model-signature")
        self.assertTrue(invalidated)
        self.assertNotIn("s5_solved", state)
        self.assertNotIn("s5_assembly", state)
        self.assertNotIn("s5_signature_solved", state)
        self.assertNotIn("s5_combo", state)
        self.assertNotIn("s5_api_combo", state)
        self.assertNotIn("s5_api_member_check", state)
        self.assertIn("changed", state["s5_results_invalidated_reason"].lower())

    def test_matching_fem_signature_keeps_solved_results(self):
        state = {
            "s5_solved": [{"result": {"case_id": "DEAD_01"}}],
            "s5_signature_solved": "same-model-signature",
        }
        self.assertFalse(invalidate_stale_fem_results(state, "same-model-signature"))
        self.assertIn("s5_solved", state)


if __name__ == "__main__":
    unittest.main()
