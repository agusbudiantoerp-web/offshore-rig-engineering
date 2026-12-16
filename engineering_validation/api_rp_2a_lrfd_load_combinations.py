"""API RP 2A-LRFD (2nd Ed., 2019) in-place load combinations.

Only Table 9.10-1 Exposure Level L-1 factors are encoded. The caller must
explicitly declare exposure level and design situation. L-2/L-3 are blocked.
Actions are signed compatible response vectors (or scalar effects).
"""
from __future__ import annotations
from typing import Mapping
import numpy as np

API_EDITION = "API RP 2A-LRFD, 2nd Edition (August 2019), reaffirmed July 2024"
API_CLAUSE = "9.10.3.2, Equation (9.10-1), Table 9.10-1"
GAMMA_F_E = 1.35
GAMMA_F_D = 1.25
DESIGN_SITUATIONS = {"PERMANENT_VARIABLE_ONLY", "OPERATING", "EXTREME_ADDITIVE", "EXTREME_OPPOSING"}


def api_rp_2a_lrfd_inplace_combination(actions: Mapping[str, object], *, exposure_level: str,
                                      design_situation: str, combination_id: str = "API2A_INPLACE") -> dict:
    """Apply Equation (9.10-1) using Table 9.10-1 L-1 factors only."""
    exposure = str(exposure_level).strip().upper()
    situation = str(design_situation).strip().upper()
    if exposure not in {"L-1", "L-2", "L-3"}:
        raise ValueError("Exposure level must be explicitly selected as L-1, L-2, or L-3.")
    if exposure != "L-1":
        raise NotImplementedError(f"Table 9.10-1 factors encoded here are for L-1 only; {exposure} is blocked.")
    if situation not in DESIGN_SITUATIONS:
        raise ValueError(f"Unsupported design situation; choose one of {sorted(DESIGN_SITUATIONS)}.")
    required = ("G1", "G2", "Q1", "Q2", "Eo", "Do", "Ee", "De")
    missing = [key for key in required if key not in actions]
    if missing:
        raise ValueError(f"Missing required action effects: {', '.join(missing)}")
    vectors, shape = {}, None
    for key in required:
        value = np.asarray(actions[key], dtype=float)
        if value.ndim > 2 or value.size == 0 or not np.all(np.isfinite(value)):
            raise ValueError(f"{key} must be a non-empty finite scalar/vector/matrix effect.")
        if shape is None:
            shape = value.shape
        elif value.shape != shape:
            raise ValueError("All action effects must have identical shapes and compatible units.")
        vectors[key] = value
    factors = {key: 0.0 for key in required}
    if situation == "PERMANENT_VARIABLE_ONLY":
        factors.update(G1=1.3, G2=1.3, Q1=1.5, Q2=1.5)
    elif situation == "OPERATING":
        factors.update(G1=1.3, G2=1.3, Q1=1.5, Q2=1.5, Eo=0.9*GAMMA_F_E, Do=0.9*GAMMA_F_E*GAMMA_F_D)
    elif situation == "EXTREME_ADDITIVE":
        factors.update(G1=1.1, G2=1.1, Q1=1.1, Ee=GAMMA_F_E, De=GAMMA_F_E*GAMMA_F_D)
    elif situation == "EXTREME_OPPOSING":
        factors.update(G1=0.9, G2=0.9, Q1=0.8, Ee=GAMMA_F_E, De=GAMMA_F_E*GAMMA_F_D)
    contributions = {key: factors[key]*vectors[key] for key in required}
    total = sum(contributions.values(), np.zeros(shape, dtype=float))
    def serialise(value):
        arr = np.asarray(value)
        return float(arr) if arr.ndim == 0 else arr.tolist()
    return {
        "combination_id": str(combination_id), "design_situation": situation, "exposure_level": exposure,
        "design_format": "LRFD", "api_reference": API_EDITION, "clause_reference": API_CLAUSE,
        "equation": "Fd = γf,G1 G1 + γf,G2 G2 + γf,Q1 Q1 + γf,Q2 Q2 + γf,Eo(Eo + γf,D Do) + γf,Ee(Ee + γf,D De)",
        "partial_load_action_factors": factors,
        "gamma_f_E": GAMMA_F_E, "gamma_f_D": GAMMA_F_D,
        "factored_contributions": {key: serialise(value) for key, value in contributions.items()},
        "design_action_effect": serialise(total),
        "assumptions": [
            "Table 9.10-1 is applied only to Exposure Level L-1.",
            "Signed action effects are supplied by the user/analysis in consistent units.",
            "Additive and opposing situations are separate checks; sign classification is not inferred.",
            "Do and De are equivalent quasi-static dynamic response effects and are not generated here.",
            "Applicability of Section 9.8 quasi-static response provisions must be assessed separately.",
        ],
        "engineering_status": "REVIEW REQUIRED", "api_compliance_status": "PARTIAL_IMPLEMENTATION_NOT_APPROVAL",
    }
