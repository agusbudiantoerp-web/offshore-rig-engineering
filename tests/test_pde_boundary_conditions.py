import unittest

import numpy as np

from engineering_validation.pde_boundary_conditions import enforce_fixed_node_derivative


class FixedNodeBoundaryConditionTests(unittest.TestCase):
    def test_all_coordinate_and_velocity_derivatives_are_zero_at_fixed_node(self):
        node_count = 4
        rhs = np.arange(12 * node_count, dtype=float) + 1.0
        constrained = enforce_fixed_node_derivative(rhs, node_count, node_index=0)
        for block in range(12):
            self.assertEqual(constrained[block * node_count], 0.0)
            self.assertEqual(constrained[block * node_count + 1], rhs[block * node_count + 1])

    def test_does_not_mutate_input(self):
        rhs = np.ones(24)
        before = rhs.copy()
        enforce_fixed_node_derivative(rhs, 2)
        np.testing.assert_array_equal(rhs, before)

    def test_supports_nonzero_fixed_node_index(self):
        rhs = np.arange(36, dtype=float)
        result = enforce_fixed_node_derivative(rhs, 3, node_index=2)
        for block in range(12):
            self.assertEqual(result[block * 3 + 2], 0.0)
            self.assertEqual(result[block * 3], rhs[block * 3])

    def test_rejects_invalid_dimensions_and_indices(self):
        with self.assertRaises(ValueError):
            enforce_fixed_node_derivative(np.zeros(10), 1)
        with self.assertRaises(ValueError):
            enforce_fixed_node_derivative(np.zeros(24), 0)
        with self.assertRaises(ValueError):
            enforce_fixed_node_derivative(np.zeros(24), 2, node_index=2)
        with self.assertRaises(ValueError):
            enforce_fixed_node_derivative(np.full(24, np.nan), 2)


if __name__ == "__main__":
    unittest.main()
