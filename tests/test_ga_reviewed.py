import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / "engineering_validation" / "reviewed_solvers" / "pipelay_profile_ga_reviewed.py"
LEGACY = ROOT / "ocean_intella" / "pipelay_profile_optimization" / "static_pipelay.py"
CHAT_TOOL = ROOT / "ocean_intella" / "quacking_dolphin" / "logic.py"
ELITISM_REVIEWED = ROOT / "engineering_validation" / "reviewed_solvers" / "elitism_reviewed.py"


class ReviewedGeneticAlgorithmTests(unittest.TestCase):
    def test_reviewed_ga_uses_validated_tonne_force_adapter(self):
        source = REVIEWED.read_text(encoding="utf-8")
        ast.parse(source, filename=str(REVIEWED))
        self.assertIn("run_validated_static_pipelay(data)", source)
        self.assertIn('result["top_tension_tonnef"]', source)
        self.assertIn("numpy.isfinite", source)
        self.assertIn("1.0e12", source)
        self.assertNotIn("from static_pipelay import static_pipe_lay", source)
        self.assertNotIn("static_pipe_lay(", source)
        self.assertIn("elitism_reviewed as elitism", source)
        self.assertIn('if not hasattr(creator, "FitnessMin"):', source)
        self.assertIn('if not hasattr(creator, "Individual"):', source)
        self.assertIn("incompatible objective weights", source)
        self.assertIn("inherited GA search filters, not a verified design-code acceptance envelope", source)
        self.assertIn("MIN_TOUCHDOWN_STRESS_RATIO = 0.3", source)
        self.assertIn("MAX_TOUCHDOWN_STRESS_RATIO = 0.6", source)
        self.assertIn("MAX_BARGE_STRESS_RATIO = 0.9", source)

    def test_reviewed_elitism_validates_hall_of_fame_before_evaluation(self):
        source = ELITISM_REVIEWED.read_text(encoding="utf-8")
        ast.parse(source, filename=str(ELITISM_REVIEWED))
        self.assertLess(source.index("if halloffame is None:"), source.index("invalid_ind = _evaluate_invalid"))
        self.assertIn("different number of fitness results", source)
        self.assertIn("halloffame maxsize must be positive and smaller", source)

    def test_legacy_solver_unit_label_conflict_is_documented_by_source(self):
        source = LEGACY.read_text(encoding="utf-8")
        self.assertIn("Ttens_tonnef = Ttens/1000", source)
        self.assertIn("# [kN]", source)
        tool_source = CHAT_TOOL.read_text(encoding="utf-8")
        self.assertIn("run_validated_static_pipelay(preflight_inputs)", tool_source)
        self.assertIn('"top_tension_unit": "tonnef"', tool_source)
        self.assertIn('"top_tension_kN": result["top_tension_kN"]', tool_source)

    def test_reviewed_ga_rejects_all_infeasible_hall_of_fame_candidate(self):
        source = REVIEWED.read_text(encoding="utf-8")
        self.assertIn("if best.fitness.values[0] >= INFEASIBLE_FITNESS:", source)
        self.assertIn("no feasible candidate", source)




    def test_reviewed_elitism_rejects_missing_hall_of_fame_before_toolbox_use(self):
        from engineering_validation.reviewed_solvers.elitism_reviewed import eaSimpleWithElitism

        class UnusedToolbox:
            def __getattr__(self, name):
                raise AssertionError("toolbox must not be accessed before precondition validation")

        with self.assertRaisesRegex(ValueError, "halloffame parameter"):
            eaSimpleWithElitism([], UnusedToolbox(), 0.9, 0.5, 10, halloffame=None)


if __name__ == "__main__":
    unittest.main()
