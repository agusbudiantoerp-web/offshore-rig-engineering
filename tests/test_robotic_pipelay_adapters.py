import ast
import json
import unittest
from pathlib import Path

from engineering_validation.robotic_slay_adapter import (
    RoboticPipelayAdapterError,
    SLayProjectInputs,
    SLaySolverControls,
    prepare_v8a_notebook,
    prepare_v8b_notebook,
    validate_slay_inputs,
    catenary_profile_reference,
    nonuniform_time_acceleration,
    _nbclient_compatible_notebook_dict,
)
from engineering_validation.pipelay_ga_project_adapter import (
    PipelayGAConfig,
    PipelayGAProjectInputs,
    PipelayGABounds,
    run_project_pipelay_ga,
)
from engineering_validation.pipelay_report import build_pipelay_ga_report_pdf, build_slay_dynamic_report_pdf

ROOT = Path(__file__).parents[1]


class RoboticSLayAdapterTests(unittest.TestCase):
    def test_v8a_in_memory_parameterization_preserves_governing_cells(self):
        path = ROOT / "ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb"
        original = json.loads(path.read_text(encoding="utf-8"))
        inputs = SLayProjectInputs(segments=8, water_depth_m=40.0)
        prepared = prepare_v8a_notebook(inputs, SLaySolverControls(max_step_s=0.1))
        changed = set(prepared["_ocean_intella_adapter"]["changed_cell_indexes"])
        self.assertIn(8, changed)
        self.assertIn(122, changed)
        allowed = {4, 8, 9, 10, 12, 21, 22, 28, 29, 31, 34, 35, 37, 38, 122, 141, 142, 146, 147, 149}
        self.assertLessEqual(changed, allowed)
        self.assertFalse(prepared["_ocean_intella_adapter"]["governing_equation_cells_modified"])
        for index, original_cell in enumerate(original["cells"]):
            if index not in changed:
                self.assertEqual(
                    "".join(prepared["cells"][index].get("source", [])),
                    "".join(original_cell.get("source", [])),
                )
        self.assertIn("N = 8", "".join(prepared["cells"][8]["source"]))
        self.assertIn("max_step=0.1", "".join(prepared["cells"][122]["source"]))
        self.assertIn("dt = np.diff(t_)", "".join(prepared["cells"][141]["source"]))
        self.assertIn("dt[:, None, None]", "".join(prepared["cells"][142]["source"]))
        self.assertIn("t_force_", "".join(prepared["cells"][146]["source"]))
        self.assertIn("t_force_", "".join(prepared["cells"][149]["source"]))

    def test_nonuniform_time_acceleration_uses_actual_sample_intervals(self):
        import numpy as np
        time_s = np.array([0.0, 0.1, 0.4, 1.0])
        velocity = (2.0 * time_s + 3.0).reshape(-1, 1)
        midpoint, acceleration = nonuniform_time_acceleration(time_s, velocity)
        np.testing.assert_allclose(midpoint, [0.05, 0.25, 0.7])
        np.testing.assert_allclose(acceleration[:, 0], [2.0, 2.0, 2.0])

    def test_nonuniform_time_acceleration_rejects_nonmonotonic_solver_times(self):
        with self.assertRaisesRegex(RoboticPipelayAdapterError, "strictly increasing"):
            nonuniform_time_acceleration([0.0, 0.2, 0.1], [[0.0], [1.0], [2.0]])

    def test_nbclient_normalizer_joins_notebook_source_line_arrays(self):
        prepared = {
            "metadata": {},
            "cells": [{"cell_type": "code", "source": ["a = 1\\n", "print(a)"]}],
            "_ocean_intella_adapter": {"source_sha256": "fixture"},
        }
        normalized = _nbclient_compatible_notebook_dict(prepared)
        self.assertEqual(normalized["cells"][0]["source"], "a = 1\\nprint(a)")
        self.assertNotIn("_ocean_intella_adapter", normalized)

    def test_v8b_stinger_execution_is_blocked_until_force_assembly_audit(self):
        with self.assertRaisesRegex(RoboticPipelayAdapterError, "tau_stinger"):
            prepare_v8b_notebook()

    def test_slay_input_preflight_rejects_invalid_geometry(self):
        self.assertEqual(validate_slay_inputs(SLayProjectInputs()), [])
        issues = validate_slay_inputs(SLayProjectInputs(pipe_wall_thickness_m=0.30))
        self.assertTrue(any("wall thickness" in issue for issue in issues))

    def test_catenary_profile_mesh_reference_refines_chord_error(self):
        inputs = SLayProjectInputs()
        coarse = catenary_profile_reference(inputs, segments=12)
        medium = catenary_profile_reference(inputs, segments=24)
        fine = catenary_profile_reference(inputs, segments=42)
        self.assertAlmostEqual(coarse["horizontal_touchdown_distance_m"], 240.9520859598, places=8)
        self.assertAlmostEqual(coarse["suspended_arc_length_m"], 244.1213361792, places=8)
        self.assertGreater(coarse["maximum_midpoint_chord_deviation_m"], medium["maximum_midpoint_chord_deviation_m"])
        self.assertGreater(medium["maximum_midpoint_chord_deviation_m"], fine["maximum_midpoint_chord_deviation_m"])
        self.assertEqual(fine["assessment_status"], "GEOMETRY_REFERENCE_ONLY_REVIEW_REQUIRED")


class ProjectPipelayGATests(unittest.TestCase):
    def test_ga_runs_with_project_inputs_and_records_traceable_result(self):
        project = PipelayGAProjectInputs(
            project_id="TEST-PIPLAY-001", project_revision="B",
            client="Example Client", facility_type="Pipelay spread",
            project_phase="FEED", engineering_domains="Offshore Installation Engineering",
            design_basis_reference="DB-001", metocean_reference="MET-001",
            input_maturity="Client-issued",
        )
        lows = (2.9, 115.0, 149.0, 7.9, 9.9, 5.9, 4.9, 134.0, 59.0)
        highs = (3.1, 117.0, 151.0, 8.1, 10.1, 6.1, 5.1, 136.0, 61.0)
        bounds = PipelayGABounds(low=lows, high=highs)
        config = PipelayGAConfig(
            population_size=8, generations=2, hall_of_fame_size=2,
            random_seed=17,
        )
        result = run_project_pipelay_ga(
            project, bounds, config,
            solver=lambda *args: (100.0, 0.4, 0.7),
        )
        self.assertEqual(result["project"]["project_id"], "TEST-PIPLAY-001")
        self.assertEqual(result["project"]["project_revision"], "B")
        self.assertEqual(result["project"]["design_basis_reference"], "DB-001")
        self.assertEqual(result["objective"]["unit"], "kN")
        self.assertEqual(len(result["search_parameters"]), 9)
        self.assertGreater(result["evaluation_count"], 0)
        self.assertEqual(result["assessment_status"], "REVIEW_REQUIRED")
        self.assertFalse(result["source_manifest"]["legacy_equations_modified"])
        repeat = run_project_pipelay_ga(
            project, bounds, config,
            solver=lambda *args: (100.0, 0.4, 0.7),
        )
        self.assertEqual(
            [x["best_value"] for x in result["search_parameters"]],
            [x["best_value"] for x in repeat["search_parameters"]],
        )

    def test_ga_rejects_invalid_search_bounds(self):
        project = PipelayGAProjectInputs(project_id="TEST-PIPLAY-002")
        bounds = PipelayGABounds(low=(0.0,) * 9, high=(0.0,) * 9)
        with self.assertRaisesRegex(ValueError, "bounds"):
            run_project_pipelay_ga(project, bounds, PipelayGAConfig(population_size=8, hall_of_fame_size=2))

    def test_ga_rejects_excessive_evaluation_budget(self):
        project = PipelayGAProjectInputs(project_id="TEST-PIPLAY-004")
        config = PipelayGAConfig(population_size=1000, generations=1000, hall_of_fame_size=5)
        with self.assertRaisesRegex(ValueError, "100,000-evaluation"):
            run_project_pipelay_ga(project, config=config)

    def test_ga_report_is_a_pdf_and_keeps_review_status(self):
        result = {
            "run_id": "test-run",
            "project": {"project_id": "TEST-PIPLAY-003", "ODs": 323.9, "ts": 14.2},
            "objective": {"name": "minimize top tension", "unit": "kN", "best_fitness_kN": 100.0, "best_top_tension_kN": 100.0},
            "constraints": {"touchdown_stress_ratio_min": 0.3, "touchdown_stress_ratio_max": 0.6, "barge_stress_ratio_max": 0.9, "penalty_multiplier": 10.0},
            "best_candidate": {"variables": {"thetaPT": 3.0}, "solver_output": {"top_tension_kN": 100.0, "touchdown_stress_ratio": 0.4, "barge_steel_stress_ratio": 0.7}, "feasible_under_legacy_screen": True},
            "search_parameters": [{"name": "thetaPT", "unit": "deg"}],
            "optimizer": {"population_size": 8, "generations": 2},
            "evaluation_count": 24,
            "source_manifest": {"static_solver": "legacy", "legacy_equations_modified": False},
            "limitations": ["Preliminary only."],
        }
        pdf = build_pipelay_ga_report_pdf(result)
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_long_run_validation_runner_is_valid_python_and_workflow_is_manual(self):
        runner = ROOT / "engineering_validation/run_robotic_slay_validation.py"
        ast.parse(runner.read_text(encoding="utf-8"))
        workflow = (ROOT / ".github/workflows/robotic-slay-long-run.yml").read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("timeout-minutes: 360", workflow)
        self.assertIn("actions/upload-artifact@v4", workflow)

    def test_slay_dynamic_report_is_a_pdf_with_project_context(self):
        result = {
            "project_context": {
                "project_name": "Test Project", "project_code": "TEST-01",
                "project_revision": "C", "engineering_domains": ["Offshore Installation Engineering"],
                "design_basis_references": {"design_basis": "DB-01", "metocean": "MET-01"},
                "input_maturity": "Client-issued",
            },
            "inputs": {"segments": 12, "water_depth_m": 34.0,
                       "submerged_pipe_mass_per_length_kg_m": 179.7,
                       "initial_horizontal_tension_N": 1515000.0, "duration_s": 5.0},
            "solver_variant": "S-lay v8a", "source_sha256": "abc123",
            "solver_success": True, "solver_message": "success",
            "state_shape": [24, 963], "top_force_recovery_horizontal_N": [100.0, 120.0],
            "execution_runtime_s": 10.0, "governing_equation_cells_modified": False,
            "run_id": "run-123",
        }
        pdf = build_slay_dynamic_report_pdf(result)
        self.assertTrue(pdf.startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()
