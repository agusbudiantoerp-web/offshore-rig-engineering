import numpy as np
import pytest

from engineering_validation.pde_bending import bending_moment_resultant


def test_bending_resultant_uses_magnitude_and_combines_orthogonal_components():
    assert bending_moment_resultant(np.array([-3.0, -4.0])) == pytest.approx(5.0)
    assert bending_moment_resultant(np.array([3.0, 4.0])) == pytest.approx(5.0)


@pytest.mark.parametrize("values", [[1.0], [1.0, 2.0, 3.0], [1.0, float("nan")]])
def test_bending_resultant_rejects_invalid_components(values):
    with pytest.raises(ValueError):
        bending_moment_resultant(values)
