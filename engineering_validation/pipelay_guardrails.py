"""Pre-flight checks for the legacy Ocean Intella static pipelay solver.

These checks reject invalid/inconsistent inputs before the legacy equations run.
They do NOT certify the underlying engineering model or replace code verification.
All geometric lengths follow the legacy solver's documented units (mm for pipe
cross-section dimensions; m for vessel geometry and water depth).
"""
from __future__ import annotations

from dataclasses import dataclass, fields
import math
from typing import Iterable


class ValidationError(ValueError):
    """Raised when an engineering input set fails pre-flight validation."""


@dataclass(frozen=True)
class StaticPipelayInputs:
    ODs: float          # steel pipe outside diameter [mm]
    ts: float           # steel wall thickness [mm]
    Es: float           # Young's modulus [GPa], as expected by legacy solver
    SMYS: float         # specified minimum yield strength [MPa]
    rho_s: float        # steel density [kg/m3]
    tFBE: float         # FBE thickness [mm]
    rhoFBE: float       # FBE density [kg/m3]
    tconc: float        # concrete coating thickness [mm]
    rho_conc: float     # concrete density [kg/m3]
    d: float            # water depth [m]
    rho_sea: float      # seawater density [kg/m3]
    mu_roller: float    # roller friction coefficient [-]
    thetaPT: float      # firing-line inclination [deg]
    LFL: float          # firing-line length [m]
    RB: float           # over-bend radius [m]
    ELPT: float         # tangent-point elevation [m]
    LPT: float          # tangent/reference horizontal distance [m]
    ELWL: float         # water-level elevation [m]
    LMP: float          # reference/marriage-point horizontal distance [m]
    RS: float           # stinger radius [m]
    CL: float           # stinger chord length [m]

    def as_legacy_args(self) -> tuple[float, ...]:
        return tuple(getattr(self, f.name) for f in fields(self))


def _finite(name: str, value: float) -> str | None:
    try:
        if not math.isfinite(float(value)):
            return f"{name} must be finite."
    except (TypeError, ValueError, OverflowError):
        return f"{name} must be a finite number."
    return None


def validate_static_pipelay_inputs(data: StaticPipelayInputs) -> list[str]:
    """Return all pre-flight issues; an empty list means checks passed only."""
    issues: list[str] = []
    for f in fields(data):
        issue = _finite(f.name, getattr(data, f.name))
        if issue:
            issues.append(issue)
    if issues:
        return issues

    positive = ("ODs", "Es", "SMYS", "rho_s", "rho_sea", "d", "RB", "RS", "LFL")
    for name in positive:
        if getattr(data, name) <= 0:
            issues.append(f"{name} must be greater than zero.")
    if data.ts <= 0 or data.ts >= data.ODs / 2:
        issues.append("ts must be greater than zero and less than half of ODs.")
    for name in ("tFBE", "tconc", "mu_roller"):
        if getattr(data, name) < 0:
            issues.append(f"{name} cannot be negative.")
    for thickness, density, label in (
        (data.tFBE, data.rhoFBE, "FBE"),
        (data.tconc, data.rho_conc, "concrete coating"),
    ):
        if thickness > 0 and density <= 0:
            issues.append(f"{label} density must be positive when its thickness is non-zero.")
    if not -90.0 < data.thetaPT < 90.0:
        issues.append("thetaPT must be strictly between -90 and 90 degrees.")
    if data.CL <= 0 or data.CL > 2 * data.RS:
        issues.append("CL must be positive and no greater than the stinger diameter (2*RS).")

    if issues:
        return issues

    try:
        # The legacy model uses arcsin((LPT + RB*sin(thetaPT) - LMP)/RB).
        x_ratio = (data.LPT + data.RB * math.sin(math.radians(data.thetaPT)) - data.LMP) / data.RB
        if not math.isfinite(x_ratio):
            issues.append("Derived over-bend geometry is outside the finite numeric range.")
            return issues
        if abs(x_ratio) > 1.0:
            issues.append("Over-bend geometry is impossible: arcsin argument is outside [-1, 1].")
            return issues
    
        theta_mp = math.degrees(math.asin(x_ratio))
        xos = data.RS * math.sin(math.radians(theta_mp))
        elob = data.ELPT + data.RB - math.sqrt(max(0.0, data.RB**2 - (data.RB * math.sin(math.radians(data.thetaPT)))**2))
        elmp = elob - data.RB + math.sqrt(max(0.0, data.RB**2 - (data.LPT + data.RB * math.sin(math.radians(data.thetaPT)) - data.LMP)**2))
        elos = elmp + data.RS - math.sqrt(max(0.0, data.RS**2 - xos**2))
        waterline_arg = 1.0 - (elos - data.ELWL) / data.RS
        if not math.isfinite(waterline_arg):
            issues.append("Derived waterline/stinger geometry is outside the finite numeric range.")
            return issues
        if not -1.0 <= waterline_arg <= 1.0:
            issues.append("Waterline/stinger geometry is impossible: arccos argument is outside [-1, 1].")
    
        theta_s_arg = data.CL / (2.0 * data.RS)
        theta_s = 2.0 * math.degrees(math.asin(theta_s_arg))
        theta_lo = theta_mp + theta_s
        if abs(1.0 - math.cos(math.radians(theta_lo))) < 1e-12:
            issues.append("Lay-off geometry makes the tension equation denominator zero or near-zero.")
    
        # Check the buoyancy state required by the legacy RTD = H/Wsub expression.
        # Match the legacy solver's Pi=3.14 for guardrail boundary parity.
        # This avoids tiny pre-flight/solver discrepancies at near-neutral buoyancy.
        legacy_pi = 3.14
        steel_area_mm2 = legacy_pi / 4.0 * (data.ODs**2 - (data.ODs - 2.0 * data.ts)**2)
        fbe_area_mm2 = legacy_pi / 4.0 * ((data.ODs + 2.0 * data.tFBE)**2 - data.ODs**2)
        conc_od = data.ODs + 2.0 * data.tFBE + 2.0 * data.tconc
        conc_area_mm2 = legacy_pi / 4.0 * (conc_od**2 - (data.ODs + 2.0 * data.tFBE)**2)
        mass_per_m = (
            steel_area_mm2 / 1e6 * data.rho_s
            + fbe_area_mm2 / 1e6 * data.rhoFBE
            + conc_area_mm2 / 1e6 * data.rho_conc
        )
        displaced_mass_per_m = legacy_pi / 4.0 * (conc_od / 1000.0)**2 * data.rho_sea
        submerged_mass_per_m = mass_per_m - displaced_mass_per_m
        if not all(math.isfinite(v) for v in (mass_per_m, displaced_mass_per_m, submerged_mass_per_m)):
            issues.append("Derived pipe mass/buoyancy values are outside the finite numeric range.")
            return issues
        if submerged_mass_per_m <= 0:
            issues.append("Pipe is neutrally buoyant or buoyant; legacy solver requires positive submerged weight.")
        else:
            # The legacy solver forms TLO and horizontal tension H before RTD = H/Wsub.
            # Reject non-positive H here to prevent zero/negative lay-off radius downstream.
            submerged_weight_per_m = submerged_mass_per_m * 9.81
            layoff_denominator = 1.0 - math.cos(math.radians(theta_lo))
            if abs(layoff_denominator) > 1e-12:
                h_lo = data.RS * layoff_denominator - (elos - data.ELWL)
                top_tension = submerged_weight_per_m * (data.d - h_lo) / layoff_denominator
                horizontal_tension = top_tension - submerged_weight_per_m * (data.d - h_lo)
                if not math.isfinite(horizontal_tension) or horizontal_tension <= 0:
                    issues.append("Lay-off horizontal tension H must be finite and positive; legacy RTD = H/Wsub must be positive.")
    
        # T2() has a denominator 1 - mu*sin((phi1-phi2)/2); guard singular/non-positive cases.
        angle_pairs: Iterable[tuple[float, float]] = (
            (theta_lo, math.degrees(math.acos(max(-1.0, min(1.0, waterline_arg))))),
            (math.degrees(math.acos(max(-1.0, min(1.0, waterline_arg)))), theta_mp),
            (theta_mp, data.thetaPT),
        )
        for phi1, phi2 in angle_pairs:
            denominator = 1.0 - data.mu_roller * math.sin(math.radians((phi1 - phi2) / 2.0))
            if denominator <= 1e-12:
                issues.append("Roller-friction tension equation has a non-positive or near-zero denominator.")
                break
        return issues
    except (ArithmeticError, ValueError):
        issues.append("Derived pipelay geometry or load values are outside the valid numeric range.")
        return issues



def normalize_legacy_tension_kN(value: float) -> dict[str, float]:
    """The legacy static_pipelay.py returns force/1000, i.e. kN, not tonne-force."""
    tension_kN = float(value)
    if not math.isfinite(tension_kN) or tension_kN < 0:
        raise ValidationError("Legacy tension result must be finite and non-negative.")
    return {
        "top_tension_kN": tension_kN,
        "top_tension_tonnef": tension_kN / 9.80665,
    }
