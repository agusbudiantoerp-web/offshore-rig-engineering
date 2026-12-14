"""Robust solver for the linear wave-dispersion relation.

Solves omega**2 = g*k*tanh(k*h) for the unique positive wave number k.
This changes the root-finding algorithm only; it does not alter the physical
linear-wave dispersion relation used by the reviewed fixed-leg notebook.
"""
from __future__ import annotations

import math

from scipy.optimize import brentq


def solve_wave_number(
    period_s: float,
    water_depth_m: float,
    gravity_m_s2: float = 9.81,
    *,
    xtol: float = 1e-12,
) -> float:
    """Return positive wave number [rad/m] for period and finite depth."""
    values = (period_s, water_depth_m, gravity_m_s2, xtol)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Wave-dispersion inputs must all be finite.")
    if period_s <= 0 or water_depth_m <= 0 or gravity_m_s2 <= 0 or xtol <= 0:
        raise ValueError("Period, water depth, gravity and xtol must be positive.")

    omega = 2.0 * math.pi / float(period_s)
    omega_sq = omega * omega

    def residual(k: float) -> float:
        return gravity_m_s2 * k * math.tanh(k * water_depth_m) - omega_sq

    # f(0) = -omega² < 0. Since g*k*tanh(k*h) is strictly increasing
    # for k > 0, doubling this upper bound must bracket the unique root.
    upper = max(2.0 * omega_sq / gravity_m_s2, 1.0 / water_depth_m)
    for _ in range(128):
        if residual(upper) >= 0.0:
            break
        upper *= 2.0
        if not math.isfinite(upper):
            raise RuntimeError("Could not bracket the positive wave-number root.")
    else:
        raise RuntimeError("Could not bracket the positive wave-number root.")

    root = brentq(residual, 0.0, upper, xtol=xtol, rtol=4.0 * math.ulp(1.0))
    if not math.isfinite(root) or root <= 0.0:
        raise RuntimeError("Wave-number solver returned a non-positive/non-finite root.")
    scale = max(omega_sq, 1.0)
    if abs(residual(root)) > 1e-10 * scale:
        raise RuntimeError("Wave-number root failed the dispersion residual check.")
    return float(root)
