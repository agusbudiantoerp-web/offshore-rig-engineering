"""Validated entry point for the inherited static pipelay calculation."""
from __future__ import annotations

import math
from typing import Callable

from .pipelay_guardrails import (
    StaticPipelayInputs,
    ValidationError,
    normalize_legacy_tension_kN,
    validate_static_pipelay_inputs,
)


def run_validated_static_pipelay(
    data: StaticPipelayInputs,
    solver: Callable[..., tuple[float, float, float]] | None = None,
) -> dict[str, float | str]:
    """Validate inputs, call the legacy solver, and label force units explicitly.

    The optional solver argument exists for deterministic tests. In production,
    the original Ocean Intella static solver is imported lazily. This wrapper
    does not alter or certify the underlying engineering equations.
    """
    issues = validate_static_pipelay_inputs(data)
    if issues:
        raise ValidationError("Static pipelay pre-flight failed: " + " ".join(issues))

    if solver is None:
        try:
            from ocean_intella.pipelay_profile_optimization.static_pipelay import static_pipe_lay
        except ImportError as exc:
            raise RuntimeError(
                "Could not import the legacy solver. Run from the repository root "
                "and install its numerical dependencies (at minimum NumPy)."
            ) from exc
        solver = static_pipe_lay

    raw_tension_kN, touchdown_ratio, barge_ratio = solver(*data.as_legacy_args())
    values = (float(raw_tension_kN), float(touchdown_ratio), float(barge_ratio))
    if not all(math.isfinite(v) for v in values):
        raise ValidationError("Legacy solver returned a non-finite result; result rejected.")
    if values[0] < 0 or values[1] < 0 or values[2] < 0:
        raise ValidationError("Legacy solver returned a negative tension/stress ratio; result rejected.")

    force = normalize_legacy_tension_kN(values[0])
    return {
        **force,
        "touchdown_stress_ratio": values[1],
        "barge_steel_stress_ratio": values[2],
        "assessment_status": "PRELIMINARY_ONLY_NOT_FOR_DESIGN_OR_OPERATIONS",
    }
