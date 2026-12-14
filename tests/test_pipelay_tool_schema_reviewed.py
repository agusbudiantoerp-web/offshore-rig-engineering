import math
import unittest

from pydantic import ValidationError as PydanticValidationError

from engineering_validation.pipelay_tool_schema_reviewed import StaticPipelayToolInputReviewed


VALID = dict(
    ODs=323.9, ts=14.2, Es=207.0, SMYS=358.0, rho_s=7850.0,
    tFBE=0.5, rhoFBE=1300.0, tconc=50.0, rho_conc=2250.0,
    d=50.0, rho_sea=1025.0, mu_roller=0.1, thetaPT=3.0,
    LFL=116.0, RB=150.0, ELPT=8.0, LPT=10.0, ELWL=6.0,
    LMP=5.0, RS=135.0, CL=60.0,
)


class ReviewedPipelayToolSchemaTests(unittest.TestCase):
    def test_fractional_dimensions_are_preserved(self):
        model = StaticPipelayToolInputReviewed(**VALID)
        self.assertEqual(model.ODs, 323.9)
        self.assertEqual(model.ts, 14.2)
        self.assertEqual(model.tFBE, 0.5)
        data = model.to_validated_solver_inputs()
        self.assertEqual(data.ODs, 323.9)
        self.assertEqual(data.ts, 14.2)

    def test_non_finite_values_are_rejected(self):
        with self.assertRaises(PydanticValidationError):
            StaticPipelayToolInputReviewed(**{**VALID, "ODs": math.nan})
        with self.assertRaises(PydanticValidationError):
            StaticPipelayToolInputReviewed(**{**VALID, "LFL": math.inf})

    def test_unknown_fields_are_rejected(self):
        with self.assertRaises(PydanticValidationError):
            StaticPipelayToolInputReviewed(**{**VALID, "unreviewed_parameter": 12})

    def test_geometrically_invalid_values_fail_solver_preflight(self):
        model = StaticPipelayToolInputReviewed(**{**VALID, "LPT": 1000.0})
        with self.assertRaisesRegex(ValueError, "arcsin argument"):
            model.to_validated_solver_inputs()


if __name__ == "__main__":
    unittest.main()
