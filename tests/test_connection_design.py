import unittest

from engineering_validation.connection_design import (
    BoltedConnection, ConnectionLoads, WeldedConnection,
    calculate_bolted_connection, calculate_welded_connection,
)


class ConnectionDesignTests(unittest.TestCase):
    def setUp(self):
        self.loads = ConnectionLoads(100_000, 80_000, 25_000, 0.3)

    def test_bolted_connection_returns_review_required_and_ratios(self):
        data = BoltedConnection(8, 20, 800, 1, 16, 450, 45, 70)
        result = calculate_bolted_connection(self.loads, data)
        self.assertEqual(result["status"], "REVIEW REQUIRED")
        self.assertIn("bolt_shear_ratio", result["utilization_ratios"])
        self.assertIn("plate_bearing_ratio", result["utilization_ratios"])
        self.assertGreater(result["nominal_screening_resistances"]["bolt_group_shear_N"], 0)

    def test_welded_connection_returns_review_required(self):
        data = WeldedConnection(8, 600, 490, 16, 450)
        result = calculate_welded_connection(self.loads, data)
        self.assertEqual(result["status"], "REVIEW REQUIRED")
        self.assertGreater(result["nominal_screening_resistances"]["effective_throat_area_mm2"], 0)

    def test_multi_row_bolt_group_distributes_moment_to_extreme_row(self):
        data = BoltedConnection(
            4, 20, 800, 1, 16, 450, 45, 70,
            bolt_rows=2, bolt_columns=2,
        )
        result = calculate_bolted_connection(self.loads, data)
        demand = result["demands"]["max_bolt_tension_demand_N"]
        self.assertGreater(demand, self.loads.axial_tension_N / data.bolt_count)
        self.assertEqual(
            result["demands"]["moment_distribution_method"],
            "elastic_bolt_group_tension_distribution_about_horizontal_axis",
        )

    def test_rejects_inconsistent_bolt_group_layout(self):
        data = BoltedConnection(
            8, 20, 800, 1, 16, 450, 45, 70,
            bolt_rows=2, bolt_columns=3,
        )
        with self.assertRaises(ValueError):
            calculate_bolted_connection(self.loads, data)

    def test_rejects_invalid_bolt_clearance(self):
        data = BoltedConnection(4, 20, 800, 1, 10, 450, 10, 15)
        with self.assertRaises(ValueError):
            calculate_bolted_connection(self.loads, data)

    def test_rejects_weld_larger_than_plate_thickness(self):
        data = WeldedConnection(20, 300, 490, 16, 450)
        with self.assertRaises(ValueError):
            calculate_welded_connection(self.loads, data)

    def test_rejects_non_finite_load(self):
        bad = ConnectionLoads(float("nan"), 1, 1, 0.3)
        with self.assertRaises(ValueError):
            calculate_bolted_connection(bad, BoltedConnection(4, 20, 800, 1, 10, 450, 40, 60))


if __name__ == "__main__":
    unittest.main()
