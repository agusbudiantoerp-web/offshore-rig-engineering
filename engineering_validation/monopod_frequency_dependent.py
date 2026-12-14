"""Conditional self-consistency diagnostic for the monopod soil-fit eigenproblem.

The helper treats the notebook's empirical soil-fit arguments as the unknown
modal circular frequency. This interpretation is conditional and is NOT wired
into the notebook or used to replace its frozen-coefficient results.
"""
from __future__ import annotations

import math
import numpy as np
from scipy.optimize import brentq


def _validate_positive(name: str, value: float) -> float:
    result = float(value)
    if not math.isfinite(result) or result <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return result


def monopod_frequency_dependent_characteristic_residual(
    omega: float,
    *,
    m: float,
    JG: float,
    J0: float,
    hG: float,
    m0: float,
    mb: float,
    hb: float,
    g: float = 9.81,
) -> float:
    """Return a dimensionless determinant residual for det(K(omega)-omega²M)."""
    values = {"omega": omega, "m": m, "JG": JG, "J0": J0,
              "hG": hG, "m0": m0, "mb": mb, "hb": hb, "g": g}
    parsed = {}
    for name, value in values.items():
        number = float(value)
        if not math.isfinite(number):
            raise ValueError(f"{name} must be finite")
        parsed[name] = number
    if parsed["omega"] < 0.0:
        raise ValueError("omega must be nonnegative")
    for name in ("m", "JG", "J0", "hG", "m0", "mb", "hb", "g"):
        if parsed[name] <= 0.0:
            raise ValueError(f"{name} must be positive")

    w = parsed["omega"]
    k1 = 2.16e9 * (1.0 - 0.0318 * w)
    k_theta = 3.63e12 * (1.0 - 0.137 * w)
    if k1 <= 0.0 or k_theta <= 0.0:
        raise ValueError("omega is outside the positive empirical soil-fit domain")
    restoring = k_theta - parsed["m0"] * parsed["g"] * parsed["hG"] + parsed["mb"] * parsed["g"] * parsed["hb"]
    K = np.array([
        [parsed["J0"] / parsed["JG"] * k1,
         -parsed["m"] * parsed["hG"] / parsed["JG"] * restoring],
        [-parsed["hG"] * k1, restoring],
    ], dtype=float)
    M = np.diag([parsed["m"], parsed["JG"]])
    dynamic_matrix = K - w * w * M
    scale = float(np.linalg.norm(dynamic_matrix, ord="fro"))
    if not math.isfinite(scale) or scale == 0.0:
        raise ValueError("characteristic matrix has invalid scale")
    return float(np.linalg.det(dynamic_matrix) / (scale * scale))


def find_monopod_frequency_dependent_roots(
    *,
    m: float = 6.15e8,
    JG: float = 8.8e11,
    J0: float = 1.66 * 8.8e11,
    hG: float = 30.7,
    m0: float = 3.56e8,
    mb: float = 2.59e8,
    hb: float = 31.7,
    g: float = 9.81,
    samples: int = 4096,
) -> tuple[float, ...]:
    """Find sign-changing positive roots in the common empirical fit domain."""
    if isinstance(samples, bool) or int(samples) != samples or samples < 32:
        raise ValueError("samples must be an integer >= 32")
    upper = min(1.0 / 0.0318, 1.0 / 0.137)
    fn = lambda value: monopod_frequency_dependent_characteristic_residual(
        value, m=m, JG=JG, J0=J0, hG=hG, m0=m0, mb=mb, hb=hb, g=g
    )
    grid = np.linspace(0.0, upper * (1.0 - 1e-10), int(samples) + 1)
    roots = []
    left_value = fn(float(grid[0]))
    for left, right in zip(grid[:-1], grid[1:]):
        right_value = fn(float(right))
        if left_value == 0.0:
            candidate = float(left)
        elif left_value * right_value < 0.0:
            candidate = float(brentq(fn, float(left), float(right), xtol=1e-12, rtol=1e-12))
        else:
            left_value = right_value
            continue
        if not roots or abs(candidate - roots[-1]) > 1e-7:
            roots.append(candidate)
        left_value = right_value
    return tuple(roots)
