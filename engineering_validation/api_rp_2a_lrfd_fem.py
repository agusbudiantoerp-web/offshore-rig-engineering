"""Connect API RP 2A-LRFD L-1 combinations to linear-static FEM result sets."""
from __future__ import annotations
from engineering_validation.geometry.fem_load_cases import combine_load_cases

ACTION_KEYS = ("G1", "G2", "Q1", "Q2", "Eo", "Do", "Ee", "De")


def combine_api_rp_2a_lrfd_fem_results(action_results: dict, combination: dict,
                                        *, combination_id: str | None = None,
                                        action_load_cases: dict | None = None) -> dict:
    """Superpose solved FEM responses using the factors from the API combination engine.

    Every nonzero-factor action must have a solved result. Zero-factor actions may
    be omitted. This operates on compatible first-order linear-static FEM results;
    it does not turn dynamic time histories into equivalent-static actions.
    """
    if str(combination.get("design_format", "")) != "LRFD":
        raise ValueError("Combination must be an API LRFD combination result.")
    if str(combination.get("exposure_level", "")) != "L-1":
        raise NotImplementedError("This integration currently supports Table 9.10-1 Exposure Level L-1 only.")
    factors = combination.get("partial_load_action_factors")
    if not isinstance(factors, dict) or any(k not in factors for k in ACTION_KEYS):
        raise ValueError("Combination result is missing one or more API action factors.")
    active = [(k, float(factors[k])) for k in ACTION_KEYS if float(factors[k]) != 0.0]
    missing = [k for k, _ in active if k not in action_results]
    if missing:
        raise ValueError("Missing solved FEM action results for nonzero-factor actions: " + ", ".join(missing))
    results = [action_results[k] for k, _ in active]
    multipliers = [factor for _, factor in active]
    load_cases = None
    if action_load_cases is not None:
        missing_loads = [k for k, _ in active if k not in action_load_cases]
        if missing_loads:
            raise ValueError("Missing FEM load-case definitions for active actions: " + ", ".join(missing_loads))
        load_cases = [action_load_cases[k] for k, _ in active]
    combined = combine_load_cases(results, multipliers,
        combination_id or str(combination.get("combination_id", "API2A_LRFD_COMBINATION")),
        load_cases=load_cases)
    combined.update({
        "api_reference": combination.get("api_reference"),
        "api_clause_reference": combination.get("clause_reference"),
        "design_situation": combination.get("design_situation"),
        "exposure_level": combination.get("exposure_level"),
        "partial_load_action_factors": dict(factors),
        "source_action_keys": [k for k, _ in active],
        "engineering_status": "REVIEW REQUIRED",
        "api_compliance_status": "PARTIAL_IMPLEMENTATION_NOT_APPROVAL",
        "combination_scope": "LINEAR_STATIC_FEM_SUPERPOSITION_ONLY",
    })
    return combined
