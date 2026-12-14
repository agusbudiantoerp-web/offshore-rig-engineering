"""Residual acceptance diagnostics for mixed-unit static equilibrium systems.

No default engineering tolerance is imposed. A pass can only be returned when
the caller supplies explicit characteristic scales and an acceptance limit.
"""
from __future__ import annotations

import numpy as np


def equilibrium_residual_metrics(residual, characteristic_scales=None, acceptance_tol=None):
    values = np.asarray(residual, dtype=float)
    if values.ndim != 1 or values.size == 0:
        raise ValueError("residual must be a non-empty one-dimensional vector")
    if not np.isfinite(values).all():
        raise ValueError("residual must contain only finite values")

    residual_l2 = float(np.linalg.norm(values, ord=2))
    residual_linf = float(np.linalg.norm(values, ord=np.inf))
    if not np.isfinite(residual_l2) or not np.isfinite(residual_linf):
        raise ValueError("raw residual norms exceed the supported numeric range")

    metrics = {
        "residual_l2": residual_l2,
        "residual_linf": residual_linf,
        "normalized_components": None,
        "normalized_l2": None,
        "normalized_linf": None,
        "governing_component_index": None,
        "acceptance_tol": None,
        "status": "REVIEW_REQUIRED",
    }
    if characteristic_scales is None:
        if acceptance_tol is not None:
            raise ValueError("characteristic_scales are required when acceptance_tol is supplied")
        return metrics

    scales = np.asarray(characteristic_scales, dtype=float)
    if scales.shape != values.shape or not np.isfinite(scales).all() or np.any(scales <= 0.0):
        raise ValueError("characteristic_scales must be finite, positive and match residual shape")
    normalized = values / scales
    if not np.isfinite(normalized).all():
        raise ValueError("normalized residual components must remain finite")
    normalized_l2 = float(np.linalg.norm(normalized, ord=2))
    normalized_linf = float(np.linalg.norm(normalized, ord=np.inf))
    if not np.isfinite(normalized_l2) or not np.isfinite(normalized_linf):
        raise ValueError("normalized residual norms exceed the supported numeric range")
    metrics["normalized_components"] = [float(value) for value in normalized]
    metrics["normalized_l2"] = normalized_l2
    metrics["normalized_linf"] = normalized_linf
    metrics["governing_component_index"] = int(np.argmax(np.abs(normalized)))

    if acceptance_tol is None:
        return metrics
    tolerance = float(acceptance_tol)
    if not np.isfinite(tolerance) or tolerance <= 0.0:
        raise ValueError("acceptance_tol must be finite and positive")
    metrics["acceptance_tol"] = tolerance
    metrics["status"] = "PASS" if metrics["normalized_linf"] <= tolerance else "FAIL"
    return metrics
