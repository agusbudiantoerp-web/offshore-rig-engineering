"""Manual CAD jacket round-trip integration: clicked-node primitives -> canonical FEM."""
import json
import math
import unittest

from engineering_validation.geometry.cad_workspace import add_node, connect_nodes
from engineering_validation.geometry.geometry_register import validate_geometry
from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog,
    infer_local_y_reference, validate_member_assignments,
)
from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case


class ManualCadJacketHandoffTests(unittest.TestCase):
    def build_manual_jacket(self):
        joints, members = [], []
        corners = {
            "SW": (0.0, 0.0), "SE": (12.0, 0.0),
            "NE": (12.0, 12.0), "NW": (0.0, 12.0),
        }
        node = {}
        for level, z in enumerate((0.0, 8.0, 16.0, 24.0)):
            for corner, (x, y) in corners.items():
                joints, jid = add_node(joints, x, y, z, f"{corner}_L{level}")
                node[(corner, level)] = jid

        pipe = {"section_shape": "PIPE", "outer_diameter_m": 1.2,
                "wall_thickness_m": 0.04, "material": "S355"}
        box = {"section_shape": "BOX", "section_width_m": 0.6,
               "section_depth_m": 0.4, "wall_thickness_m": 0.025,
               "material": "S275"}

        def draw(a, b, profile, kind, mid):
            nonlocal members
            members, _ = connect_nodes(
                joints, members, node[a], node[b], profile,
                member_id=mid, member_type=kind,
            )

        # Four manually placed legs.
        for corner in corners:
            for level in range(3):
                draw((corner, level), (corner, level + 1), pipe, "LEG",
                     f"LEG_{corner}_{level}")

        # Perimeter ring beams at every elevation.
        perimeter = (("SW", "SE"), ("SE", "NE"), ("NE", "NW"), ("NW", "SW"))
        for level in range(4):
            for a, b in perimeter:
                draw((a, level), (b, level), pipe, "BEAM",
                     f"RING_{level}_{a}_{b}")

        # X-bracing on all four faces at each of the three bays.
        faces = (("SW", "SE"), ("SE", "NE"), ("NE", "NW"), ("NW", "SW"))
        for level in range(3):
            for a, b in faces:
                draw((a, level), (b, level + 1), box, "BRACE",
                     f"BRACE_{level}_{a}_{b}_A")
                draw((b, level), (a, level + 1), box, "BRACE",
                     f"BRACE_{level}_{a}_{b}_B")

        profiles = default_profile_catalog()
        profiles.append({
            "profile_id": "CAD_BRACE_RHS_600x400x25", "section_shape": "BOX",
            "outer_diameter_m": None, "section_width_m": 0.6,
            "section_depth_m": 0.4, "wall_thickness_m": 0.025,
            "material_grade": "S275", **MATERIALS["S275"],
        })

        node_map = {str(row["joint_id"]): row for row in joints}
        for member in members:
            is_brace = member["member_type"] == "BRACE"
            member["profile_id"] = "CAD_BRACE_RHS_600x400x25" if is_brace else "CHS_1200x40"
            member["material_grade"] = "S275" if is_brace else "S355"
            start = node_map[member["start_joint"]]
            end = node_map[member["end_joint"]]
            member["local_y_reference"] = infer_local_y_reference(
                (start["x_m"], start["y_m"], start["z_m"]),
                (end["x_m"], end["y_m"], end["z_m"]),
            )
            member["section_roll_deg"] = 0.0
            member["start_connection_type"] = "WELDED"
            member["end_connection_type"] = "WELDED"
            member["start_connection_id"] = f"CAD_{member['member_id']}_A"
            member["end_connection_id"] = f"CAD_{member['member_id']}_B"
            member["start_weld_leg_mm"] = 8.0
            member["end_weld_leg_mm"] = 8.0
            member["start_bolt_count"] = member["end_bolt_count"] = 4
            member["start_bolt_diameter_mm"] = member["end_bolt_diameter_mm"] = 20.0

        self.assertEqual(len(joints), 16)
        self.assertEqual(len(members), 52)
        return joints, members, profiles

    def test_manual_jacket_publishes_without_geometry_or_assignment_loss(self):
        joints, raw_members, profiles = self.build_manual_jacket()
        assignment = validate_member_assignments(raw_members, profiles)
        self.assertTrue(assignment["valid"], assignment["issues"])
        enriched = apply_member_assignments(raw_members, profiles)
        geometry = validate_geometry(joints, enriched)
        self.assertTrue(geometry["valid"], geometry["issues"])

        payload = {
            "schema_version": "2.1",
            "model_source": "MANUAL 3D CAD",
            "joints": joints,
            "members": enriched,
            "profile_catalog": profiles,
            "engineering_status": "REVIEW REQUIRED",
        }
        published = json.loads(json.dumps(payload, sort_keys=True))
        self.assertEqual(published["joints"], joints)
        self.assertEqual(len(published["members"]), len(raw_members))
        self.assertEqual(
            {(m["member_id"], m["start_joint"], m["end_joint"]) for m in published["members"]},
            {(m["member_id"], m["start_joint"], m["end_joint"]) for m in enriched},
        )
        self.assertEqual(
            {(j["joint_id"], j["x_m"], j["y_m"], j["z_m"]) for j in published["joints"]},
            {(j["joint_id"], j["x_m"], j["y_m"], j["z_m"]) for j in joints},
        )

        brace = next(m for m in published["members"] if m["member_type"] == "BRACE")
        leg = next(m for m in published["members"] if m["member_type"] == "LEG")
        self.assertEqual((brace["section_shape"], brace["material_grade"]), ("BOX", "S275"))
        self.assertEqual(brace["material_properties"]["fy_mpa"], 275.0)
        self.assertEqual((leg["section_shape"], leg["material_grade"]), ("PIPE", "S355"))
        self.assertEqual(leg["material_properties"]["fy_mpa"], 355.0)
        self.assertTrue(all(m["start_connection_id"] and m["end_connection_id"] for m in published["members"]))
        self.assertTrue(all(m["local_y_reference"] in ("GLOBAL_X", "GLOBAL_Y", "GLOBAL_Z") for m in published["members"]))

        assembly = assemble_global_stiffness(published)
        self.assertEqual(len(assembly["element_data"]), 52)
        self.assertEqual(len(assembly["node_index"]), 16)
        self.assertTrue(all(math.isfinite(float(v)) for v in assembly["K_global_N_per_m"].ravel()))

        base_restraints = {
            j["joint_id"]: [True] * 6
            for j in published["joints"] if abs(float(j["z_m"])) < 1e-9
        }
        load = build_load_case(published, assembly, {
            "case_id": "MANUAL_CAD_JACKET_DEAD", "type": "DEAD",
        })
        response = solve_load_case(assembly, load, base_restraints)
        self.assertEqual(response["engineering_status"], "REVIEW REQUIRED")
        self.assertEqual(set(response["joint_displacements"]), set(assembly["node_index"]))
        self.assertTrue(math.isfinite(response["free_equilibrium_residual_ratio"]))
        self.assertLess(response["free_equilibrium_residual_ratio"], 1e-8)


if __name__ == "__main__":
    unittest.main()
