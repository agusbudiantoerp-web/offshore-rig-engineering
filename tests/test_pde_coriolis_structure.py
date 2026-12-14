import numpy as np
import pytest

from engineering_validation.pde_vessel_matrix_audit import coriolis_structure_diagnostic


def _inherited_coriolis_matrix(mass, velocity):
    # Exact structure transcribed from the reviewed PDE notebook.
    speed = np.linalg.norm(velocity)
    L = np.zeros((6, 6))
    L[1, 5] = 1.0
    L[2, 4] = -1.0
    return mass @ (speed * L)


def test_inherited_pde_coriolis_construction_fails_energy_structure_screen():
    mass = np.diag([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    velocity = np.array([0.7, -0.4, 0.9, 0.2, -0.6, 0.3])
    result = coriolis_structure_diagnostic(
        _inherited_coriolis_matrix(mass, velocity), velocity
    )
    assert not result["skew_symmetric_within_tolerance"]
    assert not result["power_neutral_within_tolerance"]
    assert result["quadratic_power_relative"] > 1e-6


def test_skew_symmetric_coriolis_matrix_is_power_neutral():
    raw = np.arange(36, dtype=float).reshape(6, 6)
    matrix = raw - raw.T
    velocity = np.array([1.0, -2.0, 0.5, 0.2, 0.0, 3.0])
    result = coriolis_structure_diagnostic(matrix, velocity)
    assert result["skew_symmetric_within_tolerance"]
    assert result["power_neutral_within_tolerance"]


@pytest.mark.parametrize("matrix, velocity", [
    (np.eye(2), np.ones(3)),
    (np.ones((2, 3)), np.ones(3)),
])
def test_invalid_shapes_are_rejected(matrix, velocity):
    with pytest.raises(ValueError):
        coriolis_structure_diagnostic(matrix, velocity)
