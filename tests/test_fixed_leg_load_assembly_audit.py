import unittest

from engineering_validation.benchmarks.fixed_leg_reference_case import evaluate_fixed_leg_reference_case
from engineering_validation.benchmarks.fixed_leg_load_assembly_audit import audit_member_load_table


class FixedLegLoadAssemblyAuditTests(unittest.TestCase):
    def test_reference_case_global_force_and_moment_close_independently(self):
        result = evaluate_fixed_leg_reference_case()
        audit = audit_member_load_table(
            result["member_loads"],
            result["global_resultant"],
            expected_member_ids=[member.id for member in result["model"].members],
        )
        self.assertEqual(audit["status"], "PASS")
        self.assertEqual(audit["row_count"], 52)
        self.assertEqual(audit["valid_row_count"], 52)
        self.assertEqual(audit["duplicate_member_ids"], [])
        self.assertEqual(audit["missing_member_ids"], [])
        self.assertTrue(all(item["passed"] for item in audit["component_checks"].values()))

    def test_detects_global_resultant_mismatch(self):
        result = evaluate_fixed_leg_reference_case()
        expected = dict(result["global_resultant"])
        expected["Fx_N"] += 100.0
        audit = audit_member_load_table(result["member_loads"], expected)
        self.assertEqual(audit["status"], "FAIL")
        self.assertIn("global_wrench_component_mismatch", audit["issues"])
        self.assertFalse(audit["component_checks"]["Fx_N"]["passed"])

    def test_detects_duplicate_and_missing_member_ids(self):
        result = evaluate_fixed_leg_reference_case()
        rows = list(result["member_loads"])
        rows[-1] = dict(rows[0])
        audit = audit_member_load_table(
            rows, result["global_resultant"],
            expected_member_ids=[member.id for member in result["model"].members],
        )
        self.assertEqual(audit["status"], "FAIL")
        self.assertTrue(audit["duplicate_member_ids"])
        self.assertTrue(audit["missing_member_ids"])

    def test_detects_corrupt_force_magnitude(self):
        result = evaluate_fixed_leg_reference_case()
        rows = [dict(row) for row in result["member_loads"]]
        rows[0]["force_magnitude_N"] += 500.0
        audit = audit_member_load_table(rows, result["global_resultant"])
        self.assertEqual(audit["status"], "FAIL")
        self.assertIn("invalid_member_rows", audit["issues"])

    def test_rejects_invalid_tolerance(self):
        with self.assertRaises(ValueError):
            audit_member_load_table([], {}, relative_tolerance=-1.0)


if __name__ == "__main__":
    unittest.main()
