import math
import pytest

from engineering_validation.pipelay_profile_guardrails import (
    ga_fitness_from_legacy_result,
    validate_static_pipelay_inputs,
    validate_static_pipelay_result,
)


BASE = dict(
    ODs=323.9, ts=14.2, Es=207, SMYS=358, rho_s=7850,
    tFBE=0.5, rhoFBE=1300, tconc=50, rho_conc=2250,
    d=50, rho_sea=1025, mu_roller=0.1, thetaPT=3, LFL=116,
    RB=150, ELPT=8, LPT=10, ELWL=6, LMP=5, RS=135, CL=60,
)


def test_valid_reference_geometry_is_inside_solver_domain():
    assert validate_static_pipelay_inputs(**BASE) is True


@pytest.mark.parametrize("patch", [
    {"ODs": float("nan")},
    {"ts": 200},
    {"RB": 1},
    {"CL": 400},
    {"RS": 0},
    {"d": -1},
    {"mu_roller": -0.1},
])
def test_invalid_geometry_and_material_inputs_are_rejected(patch):
    values = {**BASE, **patch}
    with pytest.raises(ValueError):
        validate_static_pipelay_inputs(**values)


def test_legacy_first_output_is_exposed_as_kilonewtons_not_tonne_force():
    checked = validate_static_pipelay_result((1250.0, 0.4, 0.7))
    assert checked["tension_kN"] == 1250.0
    assert "tension_tonnef" not in checked


@pytest.mark.parametrize("result", [
    (float("nan"), 0.4, 0.7),
    (float("inf"), 0.4, 0.7),
    (-1.0, 0.4, 0.7),
    (100.0, float("nan"), 0.7),
    (100.0, 0.4, float("inf")),
])
def test_invalid_solver_results_are_rejected(result):
    with pytest.raises(ValueError):
        validate_static_pipelay_result(result)


def test_ga_invalid_results_receive_large_finite_penalty():
    assert ga_fitness_from_legacy_result((float("nan"), 0.4, 0.7)) == (1.0e12,)


def test_ga_valid_feasible_result_keeps_kilonewton_objective():
    assert ga_fitness_from_legacy_result((100.0, 0.4, 0.7)) == (100.0,)


def test_ga_stress_limit_violation_is_penalized():
    assert ga_fitness_from_legacy_result((100.0, 0.7, 0.7)) == (1000.0,)
