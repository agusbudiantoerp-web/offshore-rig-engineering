"""Static pipelay input/output contracts.

This module deliberately wraps the inherited solver without changing its equations.
The legacy function's first return value is numerically kN (N / 1000), despite
its historical local name `Ttens_tonnef`. No tonne-force conversion is applied here.
"""
from __future__ import annotations

import math
from typing import Iterable


def _finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def validate_static_pipelay_inputs(
    ODs, ts, Es, SMYS, rho_s, tFBE, rhoFBE, tconc, rho_conc,
    d, rho_sea, mu_roller, thetaPT, LFL, RB, ELPT, LPT, ELWL, LMP, RS, CL,
):
    """Reject inputs outside the inherited static solver's mathematical domain.

    Dimensional convention follows the legacy function: pipe diameters and
    thicknesses in mm; E and SMYS in GPa and MPa respectively; lengths/radii
    in m; densities in kg/m3; angles in degrees.
    """
    values = locals().copy()
    for name, value in values.items():
        _finite(name, value)

    positive = ("ODs", "Es", "SMYS", "rho_s", "rhoFBE", "rho_conc",
                "d", "rho_sea", "LFL", "RB", "RS")
    for name in positive:
        if values[name] <= 0:
            raise ValueError(f"{name} must be > 0")
    if not 0 < 2 * ts < ODs:
        raise ValueError("steel wall thickness must satisfy 0 < 2*ts < ODs")
    if min(tFBE, tconc) < 0:
        raise ValueError("coating thicknesses cannot be negative")
    if min(rhoFBE, rho_conc, rho_sea, rho_s) <= 0:
        raise ValueError("all material and seawater densities must be > 0")
    if mu_roller < 0:
        raise ValueError("mu_roller cannot be negative")

    theta_pt = math.radians(thetaPT)
    x_ob = RB * math.sin(theta_pt)
    if RB * RB - x_ob * x_ob < -1e-10:
        raise ValueError("over-bend geometry has an invalid square-root domain")
    q = LPT + x_ob - LMP
    if abs(q) > RB:
        raise ValueError("marriage-point offset lies outside the over-bend radius")
    theta_mp = math.asin(q / RB)
    x_os = RS * math.sin(theta_mp)
    if abs(CL / (2 * RS)) > 1:
        raise ValueError("stinger chord CL must satisfy abs(CL) <= 2*RS")
    theta_s = 2 * math.asin(CL / (2 * RS))
    el_ob = ELPT + RB - math.sqrt(max(0.0, RB * RB - x_ob * x_ob))
    el_mp = el_ob - RB + math.sqrt(max(0.0, RB * RB - q * q))
    el_os = el_mp + RS - math.sqrt(max(0.0, RS * RS - x_os * x_os))
    theta_wl_arg = 1 - (el_os - ELWL) / RS
    if not -1 <= theta_wl_arg <= 1:
        raise ValueError("waterline/stinger geometry gives an invalid arccos argument")
    theta_lo = theta_mp + theta_s
    if abs(1 - math.cos(theta_lo)) < 1e-12:
        raise ValueError("over-bend lift-off angle makes the tension equation singular")

    # The legacy equations divide by submerged weight and touchdown radius.
    Di = ODs - 2 * ts
    Dac = ODs + 2 * tFBE
    Dcoat = Dac + 2 * tconc
    area_s = math.pi / 4 * (ODs * ODs - Di * Di)
    mass_dry = (
        area_s * rho_s
        + math.pi / 4 * (Dac * Dac - ODs * ODs) * rhoFBE
        + math.pi / 4 * (Dcoat * Dcoat - Dac * Dac) * rho_conc
    ) / 1e6
    mass_sea = (math.pi / 4 * Dcoat * Dcoat * rho_sea) / 1e6
    if mass_dry - mass_sea <= 0:
        raise ValueError("selected pipe/coating geometry has non-positive submerged weight")
    return True


def validate_static_pipelay_result(result: Iterable[float]) -> dict:
    """Validate legacy result tuple and expose the first value with correct units.

    Legacy output 0 is kN, not tonne-force. Stress outputs are dimensionless ratios.
    """
    try:
        tension_kN, touchdown_ratio, overbend_ratio = (float(v) for v in result)
    except Exception as exc:
        raise ValueError("legacy solver must return exactly three numeric values") from exc
    vals = (tension_kN, touchdown_ratio, overbend_ratio)
    if not all(math.isfinite(v) for v in vals):
        raise ValueError("legacy solver returned NaN or infinity")
    if tension_kN < 0:
        raise ValueError("legacy solver returned negative tension")
    if touchdown_ratio < 0 or overbend_ratio < 0:
        raise ValueError("stress ratios cannot be negative")
    return {
        "tension_kN": tension_kN,
        "touchdown_stress_ratio": touchdown_ratio,
        "overbend_stress_ratio": overbend_ratio,
    }


def ga_fitness_from_legacy_result(result, penalty: float = 10.0) -> tuple[float]:
    """Return a finite minimization fitness; invalid solver states receive a penalty."""
    penalty = _finite("penalty", penalty)
    if penalty <= 1:
        raise ValueError("penalty must be > 1")
    try:
        checked = validate_static_pipelay_result(result)
    except (TypeError, ValueError, OverflowError):
        return (1.0e12,)
    return (checked["tension_kN"] * penalty
            if checked["touchdown_stress_ratio"] > 0.6
            or checked["touchdown_stress_ratio"] < 0.3
            or checked["overbend_stress_ratio"] > 0.9
            else checked["tension_kN"],)
