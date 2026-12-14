import pytest

from engineering_validation.monopod_matrix_diagnostic import (
    relative_off_diagonal_mismatch,
)


def test_identical_off_diagonal_terms_are_symmetric():
    assert relative_off_diagonal_mismatch(-12.0, -12.0) == 0.0


def test_reports_relative_mismatch_without_enforcing_a_threshold():
    value = relative_off_diagonal_mismatch(-64079198156.44943, -63697185216.0)
    assert value == pytest.approx(0.005963, rel=2e-3)
    # Diagnostic only: no engineering acceptance threshold is imposed.


@pytest.mark.parametrize("values", [(float("nan"), 1.0), (1.0, float("inf"))])
def test_rejects_non_finite_matrix_terms(values):
    with pytest.raises(ValueError, match="finite"):
        relative_off_diagonal_mismatch(*values)


def test_two_zero_terms_have_zero_relative_mismatch():
    assert relative_off_diagonal_mismatch(0.0, 0.0) == 0.0
