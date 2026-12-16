import unittest

from engineering_validation.standards_registry import (
    METHODS, get_standard, list_standards, resolve_design_basis, get_default_design_basis,
    API_RP_2A_LRFD_DOCUMENT_CONTROL,
)


class StandardsRegistryTests(unittest.TestCase):
    def test_catalog_contains_indonesia_and_major_global_families(self):
        codes = {item["code"] for item in list_standards()}
        for code in ("SNI 1729", "AISC 360", "API RP 2A-WSD", "ISO 19902",
                     "EN 1993", "ASME BPVC VIII", "ASTM A36/A36M",
                     "AWS D1.1", "CSA S16", "GB 50017", "JIS B 1186"):
            self.assertIn(code, codes)

    def test_material_specification_is_not_misclassified_as_design_code(self):
        self.assertEqual(get_standard("ASTM A36/A36M")["role"], "MATERIAL")
        self.assertEqual(get_standard("AISC 360")["role"], "DESIGN")

    def test_method_and_standard_are_captured_but_not_claimed_implemented(self):
        basis = resolve_design_basis("AISC 360", "LRFD", "2022", "US")
        self.assertEqual(basis["method"], "LRFD")
        self.assertFalse(basis["numerical_code_checks_enabled"])
        self.assertEqual(basis["implementation_status"], "CATALOG_ONLY")
        self.assertIn("BASIS_CAPTURE", basis["calculation_effect"])

    def test_unknown_code_and_method_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_design_basis("MADE-UP CODE", "LRFD")
        with self.assertRaises(ValueError):
            resolve_design_basis("AISC 360", "MADE-UP METHOD")

    def test_selected_offshore_basis_is_api_lrfd_2019_and_fail_closed(self):
        basis = get_default_design_basis()
        self.assertEqual(basis["standard_code"], "API RP 2A-LRFD")
        self.assertEqual(basis["method"], "LRFD")
        self.assertEqual(basis["edition"], "2nd Edition (2019)")
        self.assertFalse(basis["numerical_code_checks_enabled"])
        self.assertEqual(basis["engineering_status"], "REVIEW REQUIRED")

    def test_api_lrfd_document_control_separates_metadata_from_licensed_clause_review(self):
        control = API_RP_2A_LRFD_DOCUMENT_CONTROL
        self.assertEqual(control["designation"], "API RP 2A-LRFD:2019(R2024)")
        self.assertEqual(control["edition"], "2nd Edition, August 2019")
        self.assertEqual(control["reaffirmed"], "July 2024")
        self.assertEqual(control["bibliographic_status"], "PUBLIC_METADATA_VERIFIED")
        self.assertEqual(control["licensed_full_text_status"], "NOT_PROVIDED_FOR_REVIEW")
        self.assertEqual(control["clause_verification_status"], "NOT_STARTED")
        self.assertFalse(control["numerical_code_checks_enabled"])
        self.assertEqual(get_default_design_basis()["document_control"], control)

    def test_registered_api_editions_are_exact(self):
        self.assertEqual(resolve_design_basis("API RP 2A-LRFD", "LRFD",
            "2nd Edition (2019)")["method"], "LRFD")
        legacy = resolve_design_basis("API RP 2A-LRFD", "LRFD", "1st Edition (1993)")
        self.assertIn("differs from the registered reference", legacy["edition_reference_warning"])

    def test_method_catalog_is_nonempty(self):
        self.assertIn("ASD", METHODS)
        self.assertIn("LRFD", METHODS)
        self.assertIn("WSD", METHODS)

    def test_api_rp_2a_lrfd_and_wsd_pairing(self):
        lrfd = resolve_design_basis("API RP 2A-LRFD", "LRFD")
        wsd = resolve_design_basis("API RP 2A-WSD", "WSD")
        self.assertEqual(lrfd["method"], "LRFD")
        self.assertEqual(wsd["method"], "WSD")
        with self.assertRaises(ValueError):
            resolve_design_basis("API RP 2A-LRFD", "WSD")
        with self.assertRaises(ValueError):
            resolve_design_basis("API RP 2A-WSD", "LRFD")


if __name__ == "__main__":
    unittest.main()
