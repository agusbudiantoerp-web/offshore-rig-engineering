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


def build_api_rp_2a_lrfd_fem_combination(action_results: dict, *, exposure_level: str,
        design_situation: str, combination_id: str,
        action_load_cases: dict | None = None) -> dict:
    """Build factor inputs from solved FEM end actions and return the combined FEM response.

    The caller maps each active API action key to a separately solved static FEM case.
    Inactive action vectors are explicit zeros. Active action effects are flattened
    in stable member order so the combination engine records the actual FEM action
    vector as well as the factored response.
    """
    import numpy as np
    from engineering_validation.api_rp_2a_lrfd_load_combinations import api_rp_2a_lrfd_inplace_combination

    situation = str(design_situation).strip().upper()
    active_by_situation = {
        "PERMANENT_VARIABLE_ONLY": ("G1", "G2", "Q1", "Q2"),
        "OPERATING": ("G1", "G2", "Q1", "Q2", "Eo", "Do"),
        "EXTREME_ADDITIVE": ("G1", "G2", "Q1", "Ee", "De"),
        "EXTREME_OPPOSING": ("G1", "G2", "Q1", "Ee", "De"),
    }
    if situation not in active_by_situation:
        raise ValueError("Unsupported API design situation.")
    active = active_by_situation[situation]
    missing = [key for key in active if key not in action_results]
    if missing:
        raise ValueError("Map solved FEM results for active API actions: " + ", ".join(missing))
    if action_load_cases is not None:
        missing_loads = [key for key in active if key not in action_load_cases]
        if missing_loads:
            raise ValueError("Map FEM load-case definitions for active API actions: " + ", ".join(missing_loads))

    member_ids = [str(x["member_id"]) for x in action_results[active[0]]["member_responses"]]
    if len(member_ids) != len(set(member_ids)):
        raise ValueError("FEM member response IDs must be unique.")
    vectors = {}
    for key in active:
        rows = action_results[key]["member_responses"]
        by_id = {str(x["member_id"]): x for x in rows}
        if set(by_id) != set(member_ids):
            raise ValueError(f"{key}: FEM member response set differs from the reference action.")
        vectors[key] = np.concatenate([
            np.asarray(by_id[mid]["end_actions_local_N_Nm"], dtype=float) for mid in member_ids
        ])
        if vectors[key].ndim != 1 or not np.all(np.isfinite(vectors[key])):
            raise ValueError(f"{key}: FEM end actions must be finite.")
    zero = np.zeros_like(vectors[active[0]])
    action_effects = {key: vectors.get(key, zero) for key in ACTION_KEYS}
    combination = api_rp_2a_lrfd_inplace_combination(
        action_effects, exposure_level=exposure_level,
        design_situation=situation, combination_id=combination_id)
    combined = combine_api_rp_2a_lrfd_fem_results(
        action_results, combination, combination_id=combination_id,
        action_load_cases=action_load_cases)
    combined["member_id_order"] = member_ids
    combined["design_action_effect_vector_N_Nm"] = combination["design_action_effect"]
    combined["api_action_factored_contributions_N_Nm"] = combination["factored_contributions"]
    return combined
