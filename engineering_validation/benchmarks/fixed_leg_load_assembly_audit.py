"""Independent audit of member-wise hydrodynamic resultant tables.

This module deliberately uses only exported member rows and the declared global
resultant. It does not call the production/reference aggregation routine.
All quantities are SI: N, N m, m.
"""
from __future__ import annotations

import math
from collections import Counter
from typing import Iterable, Mapping


_FORCE_KEYS = ("Fx_N", "Fy_N", "Fz_N")
_MOMENT_KEYS = ("Mx_Nm", "My_Nm", "Mz_Nm")
_REQUIRED_KEYS = (
    "member_id", "diameter_m", "submerged_length_m",
    *_FORCE_KEYS, *_MOMENT_KEYS, "force_magnitude_N",
)


def audit_member_load_table(
    member_rows: Iterable[Mapping],
    expected_global_resultant: Mapping,
    *,
    expected_member_ids: Iterable[str] | None = None,
    relative_tolerance: float = 1e-9,
    force_absolute_tolerance_N: float = 1e-6,
    moment_absolute_tolerance_Nm: float = 1e-6,
) -> dict:
    """Independently sum member forces/moments and compare with global values.

    Duplicate IDs, missing/extra IDs, malformed/non-finite values, invalid
    dimensions, and inconsistent force magnitudes fail the audit. Component
    comparisons use abs_tol + rel_tol * max(|calculated|, |expected|, 1).
    """
    tolerances = (
        relative_tolerance, force_absolute_tolerance_N,
        moment_absolute_tolerance_Nm,
    )
    if not all(math.isfinite(float(x)) and float(x) >= 0 for x in tolerances):
        raise ValueError("audit tolerances must be finite and nonnegative.")

    rows = list(member_rows)
    issues: list[str] = []
    ids = [str(row.get("member_id", "")) for row in rows]
    counts = Counter(ids)
    duplicates = sorted(key for key, count in counts.items() if count > 1)
    if duplicates:
        issues.append("duplicate_member_ids")

    if expected_member_ids is not None:
        expected_ids = set(str(x) for x in expected_member_ids)
        actual_ids = set(ids)
        missing_ids = sorted(expected_ids - actual_ids)
        unexpected_ids = sorted(actual_ids - expected_ids)
        if missing_ids:
            issues.append("missing_member_ids")
        if unexpected_ids:
            issues.append("unexpected_member_ids")
    else:
        missing_ids, unexpected_ids = [], []

    valid_rows = []
    invalid_rows = []
    for index, row in enumerate(rows):
        missing_keys = [key for key in _REQUIRED_KEYS if key not in row]
        if missing_keys:
            invalid_rows.append({"row": index, "member_id": ids[index],
                                 "reason": "missing_fields", "fields": missing_keys})
            continue
        try:
            values = {key: float(row[key]) for key in (
                "diameter_m", "submerged_length_m", *_FORCE_KEYS,
                *_MOMENT_KEYS, "force_magnitude_N",
            )}
        except (TypeError, ValueError, OverflowError):
            invalid_rows.append({"row": index, "member_id": ids[index],
                                 "reason": "non_numeric_value"})
            continue
        if not all(math.isfinite(value) for value in values.values()):
            invalid_rows.append({"row": index, "member_id": ids[index],
                                 "reason": "non_finite_value"})
            continue
        if not ids[index].strip() or values["diameter_m"] <= 0 or values["submerged_length_m"] < 0:
            invalid_rows.append({"row": index, "member_id": ids[index],
                                 "reason": "invalid_identity_or_geometry"})
            continue
        calculated_magnitude = math.sqrt(sum(values[key] ** 2 for key in _FORCE_KEYS))
        magnitude_tol = force_absolute_tolerance_N + relative_tolerance * max(
            calculated_magnitude, values["force_magnitude_N"], 1.0
        )
        if abs(calculated_magnitude - values["force_magnitude_N"]) > magnitude_tol:
            invalid_rows.append({"row": index, "member_id": ids[index],
                                 "reason": "force_magnitude_mismatch"})
            continue
        valid_rows.append(values)

    if invalid_rows:
        issues.append("invalid_member_rows")

    force_sum = {key: math.fsum(row[key] for row in valid_rows) for key in _FORCE_KEYS}
    moment_sum = {key: math.fsum(row[key] for row in valid_rows) for key in _MOMENT_KEYS}
    component_checks = {}
    for key in (*_FORCE_KEYS, *_MOMENT_KEYS):
        try:
            expected = float(expected_global_resultant[key])
        except (KeyError, TypeError, ValueError, OverflowError):
            issues.append("invalid_expected_global_resultant")
            component_checks[key] = {
                "calculated": force_sum.get(key, moment_sum.get(key)),
                "expected": None, "residual": None, "tolerance": None, "passed": False,
            }
            continue
        if not math.isfinite(expected):
            issues.append("invalid_expected_global_resultant")
            component_checks[key] = {
                "calculated": force_sum.get(key, moment_sum.get(key)),
                "expected": expected, "residual": None, "tolerance": None, "passed": False,
            }
            continue
        calculated = force_sum[key] if key in force_sum else moment_sum[key]
        absolute_tolerance = (
            force_absolute_tolerance_N if key in _FORCE_KEYS
            else moment_absolute_tolerance_Nm
        )
        tolerance = absolute_tolerance + relative_tolerance * max(
            abs(calculated), abs(expected), 1.0
        )
        residual = calculated - expected
        passed = abs(residual) <= tolerance
        component_checks[key] = {
            "calculated": calculated, "expected": expected,
            "residual": residual, "tolerance": tolerance, "passed": passed,
        }
        if not passed:
            issues.append("global_wrench_component_mismatch")

    # Preserve first occurrence order while removing duplicate issue labels.
    issues = list(dict.fromkeys(issues))
    return {
        "status": "PASS" if not issues else "FAIL",
        "row_count": len(rows),
        "valid_row_count": len(valid_rows),
        "unique_member_count": len(set(ids)),
        "duplicate_member_ids": duplicates,
        "missing_member_ids": missing_ids,
        "unexpected_member_ids": unexpected_ids,
        "invalid_rows": invalid_rows,
        "summed_wrench": {**force_sum, **moment_sum},
        "component_checks": component_checks,
        "issues": issues,
    }
