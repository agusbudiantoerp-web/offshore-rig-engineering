"""Static syntax guard for the interactive benchmark page."""
from pathlib import Path
import unittest


class OffshoreBenchmarkPageSourceTests(unittest.TestCase):
    def test_streamlit_page_compiles_without_execution(self):
        path = (Path(__file__).resolve().parents[1]
                / "ocean_intella" / "quacking_dolphin" / "pages"
                / "1_Offshore_Structural_Benchmarks.py")
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")

    def test_page_exposes_both_reference_workflows(self):
        path = (Path(__file__).resolve().parents[1]
                / "ocean_intella" / "quacking_dolphin" / "pages"
                / "1_Offshore_Structural_Benchmarks.py")
        source = path.read_text(encoding="utf-8")
        self.assertIn("evaluate_fixed_leg_reference_case", source)
        self.assertIn("independent_jackup_finite_depth_benchmark", source)
        self.assertIn("Scatter3d", source)
        self.assertIn("Download member load CSV", source)
        self.assertIn("evaluate_fixed_leg_jacket_beam_loads", source)
        self.assertIn("Download beam projection diagnostics CSV", source)
        self.assertIn("Download assembled nodal loads CSV", source)
        self.assertIn("Global load projection equilibrium", source)
        self.assertIn("Fx_start_N", source)
        self.assertIn("Mz_end_Nm", source)
        self.assertIn("maximum_member_force_relative_residual", source)
        self.assertIn("load_projection_tolerance_relative", source)


if __name__ == "__main__":
    unittest.main()
