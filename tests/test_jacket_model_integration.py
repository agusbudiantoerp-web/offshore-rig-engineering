"""End-to-end canonical jacket -> assignments -> FEM integration tests."""
import math
import unittest

from engineering_validation.geometry.main_structure_model import (
    build_template, canonical_model_signature,
)
from engineering_validation.geometry.geometry_register import validate_geometry
from engineering_validation.geometry.member_assignment import (
    MATERIALS, apply_member_assignments, default_profile_catalog, infer_local_y_reference,
    validate_member_assignments,
)
from engineering_validation.geometry.fem_frame import assemble_global_stiffness
from engineering_validation.geometry.fem_load_cases import build_load_case, solve_load_case


class JacketModelIntegrationTests(unittest.TestCase):
    def build_assigned_jacket(self):
        pipe = {"section_shape": "PIPE", "outer_diameter_m": 1.2,
                "wall_thickness_m": 0.04, "material": "S355"}
        joints, members = build_template(
            "Fixed jacket (4-leg)", bay_x_m=12.0, bay_y_m=12.0,
            height_m=24.0, bays_z=3, profile=pipe,
        )
        profiles = default_profile_catalog()
        profiles.append({
            "profile_id": "BRACE_RHS_600x400x25", "section_shape": "BOX",
            "outer_diameter_m": None, "section_width_m": 0.6,
            "section_depth_m": 0.4, "wall_thickness_m": 0.025,
            "material_grade": "S275", **MATERIALS["S275"],
        })
        for member in members:
            is_brace = str(member.get("member_type", "")).upper() == "BRACE"
            member["profile_id"] = "BRACE_RHS_600x400x25" if is_brace else "CHS_1200x40"
            member["material_grade"] = "S275" if is_brace else "S355"
            node_map = {str(j["joint_id"]): j for j in joints}
            start_node, end_node = node_map[member["start_joint"]], node_map[member["end_joint"]]
            member["local_y_reference"] = infer_local_y_reference(
                [start_node["x_m"], start_node["y_m"], start_node["z_m"]],
                [end_node["x_m"], end_node["y_m"], end_node["z_m"]],
            )
            member["start_connection_id"] = f"CONN_{member['member_id']}_A"
            member["end_connection_id"] = f"CONN_{member['member_id']}_B"
        assignment = validate_member_assignments(members, profiles)
        self.assertTrue(assignment["valid"], assignment["issues"])
        enriched = apply_member_assignments(members, profiles)
        model = {
            "schema_version": "2.1",
            "model_source": "INTEGRATION_TEST_FIXED_JACKET",
            "joints": joints,
            "members": enriched,
            "profile_catalog": profiles,
            "engineering_status": "REVIEW REQUIRED",
        }
        geometry = validate_geometry(joints, enriched)
        self.assertTrue(geometry["valid"], geometry["issues"])
        return model

    def test_complete_jacket_assignments_assemble_and_solve(self):
        model = self.build_assigned_jacket()
        self.assertGreaterEqual(len(model["joints"]), 16)
        self.assertGreater(len(model["members"]), 30)
        brace = next(m for m in model["members"] if m["member_type"] == "BRACE")
        leg = next(m for m in model["members"] if m["member_type"] == "LEG")
        self.assertEqual(brace["section_shape"], "BOX")
        self.assertEqual(brace["material_properties"]["fy_mpa"], 275.0)
        self.assertEqual(leg["section_shape"], "PIPE")
        self.assertEqual(leg["material_properties"]["fy_mpa"], 355.0)

        assembly = assemble_global_stiffness(model)
        self.assertEqual(len(assembly["element_data"]), len(model["members"]))
        self.assertTrue(all(math.isfinite(float(v)) for v in assembly["K_global_N_per_m"].ravel()))

        bottom_nodes = {
            str(j["joint_id"]): [True] * 6
            for j in model["joints"] if abs(float(j["z_m"])) <= 1e-9
        }
        load = build_load_case(model, assembly, {
            "case_id": "JACKET_DEAD_01", "type": "DEAD",
        })
        response = solve_load_case(assembly, load, bottom_nodes)
        self.assertEqual(response["engineering_status"], "REVIEW REQUIRED")
        self.assertTrue(math.isfinite(response["free_equilibrium_residual_ratio"]))
        self.assertLess(response["free_equilibrium_residual_ratio"], 1e-8)
        self.assertEqual(set(response["joint_displacements"]), {
            str(j["joint_id"]) for j in model["joints"]
        })

    def test_single_member_profile_change_does_not_mutate_other_members(self):
        from engineering_validation.geometry.member_assignment import update_member_assignment
        model = self.build_assigned_jacket()
        original = [dict(row) for row in model["members"]]
        target = original[0]["member_id"]
        changed = update_member_assignment(original, target, {
            "profile_id": "BRACE_RHS_600x400x25", "material_grade": "S275",
        })
        self.assertEqual(changed[0]["profile_id"], "BRACE_RHS_600x400x25")
        for before, after in zip(original[1:], changed[1:]):
            self.assertEqual(before, after)
        self.assertEqual(original[0]["profile_id"], "CHS_1200x40")

    def test_fem_fingerprint_changes_for_geometry_profile_and_material_edits(self):
        model = self.build_assigned_jacket()
        baseline = canonical_model_signature(model)
        geometry_edit = {**model, "joints": [dict(x) for x in model["joints"]]}
        geometry_edit["joints"][0]["x_m"] += 0.125
        profile_edit = {**model, "profile_catalog": [dict(x) for x in model["profile_catalog"]]}
        profile_edit["profile_catalog"][0]["wall_thickness_m"] += 0.001
        material_edit = {**model, "members": [dict(x) for x in model["members"]]}
        material_edit["members"][0]["material_properties"] = dict(
            material_edit["members"][0]["material_properties"]
        )
        material_edit["members"][0]["material_properties"]["elastic_modulus_mpa"] = 195000.0
        self.assertNotEqual(baseline, canonical_model_signature(geometry_edit))
        self.assertNotEqual(baseline, canonical_model_signature(profile_edit))
        self.assertNotEqual(baseline, canonical_model_signature(material_edit))


if __name__ == "__main__":
    unittest.main()
