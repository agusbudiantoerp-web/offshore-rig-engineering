"""Independent dimensional check for the PDE notebook's submerged pipe mass input.

This diagnostic does not modify or supply values to the solver. It compares a
candidate effective submerged mass per unit length against steel mass minus
external displaced-water mass for a bare, empty pipe section.
"""
from __future__ import annotations

import math


def audit_submerged_pipe_mass_consistency(
    *,
    outer_diameter_m: float,
    inner_diameter_m: float,
    steel_density_kg_m3: float,
    water_density_kg_m3: float,
    reported_submerged_mass_kg_m: float,
    relative_tolerance: float = 0.01,
) -> dict[str, float | str]:
    """Compare reported kg/m with bare-pipe steel mass less buoyancy.

    The comparison excludes coatings, contents, marine growth, added mass,
    and any other distributed mass/load terms. MATCH means only numerical
    consistency with this deliberately narrow reference model.
    """
    values = {
        "outer_diameter_m": outer_diameter_m,
        "inner_diameter_m": inner_diameter_m,
        "steel_density_kg_m3": steel_density_kg_m3,
        "water_density_kg_m3": water_density_kg_m3,
        "reported_submerged_mass_kg_m": reported_submerged_mass_kg_m,
        "relative_tolerance": relative_tolerance,
    }
    converted: dict[str, float] = {}
    for name, value in values.items():
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{name} must be a finite number") from exc
        if not math.isfinite(number):
            raise ValueError(f"{name} must be a finite number")
        converted[name] = number

    od = converted["outer_diameter_m"]
    id_ = converted["inner_diameter_m"]
    rho_s = converted["steel_density_kg_m3"]
    rho_w = converted["water_density_kg_m3"]
    reported = converted["reported_submerged_mass_kg_m"]
    tolerance = converted["relative_tolerance"]

    if not (od > id_ > 0.0):
        raise ValueError("diameters must satisfy outer > inner > 0")
    if rho_s <= 0.0 or rho_w <= 0.0 or reported <= 0.0:
        raise ValueError("densities and reported mass must be positive")
    if tolerance < 0.0:
        raise ValueError("relative_tolerance must be non-negative")

    steel_area = (math.pi / 4.0) * (od - id_) * (od + id_)
    displaced_area = (math.pi / 4.0) * od * od
    steel_mass = steel_area * rho_s
    displaced_mass = displaced_area * rho_w
    submerged_mass = steel_mass - displaced_mass
    if not all(math.isfinite(x) for x in (
        steel_area, displaced_area, steel_mass, displaced_mass, submerged_mass
    )):
        raise ValueError("derived mass quantities must be finite")
    if submerged_mass <= 0.0:
        raise ValueError("reference submerged mass must be positive")

    relative_difference = abs(reported - submerged_mass) / submerged_mass
    return {
        "steel_area_m2": steel_area,
        "displaced_area_m2": displaced_area,
        "steel_mass_kg_m": steel_mass,
        "displaced_water_mass_kg_m": displaced_mass,
        "reference_submerged_mass_kg_m": submerged_mass,
        "reported_submerged_mass_kg_m": reported,
        "relative_difference": relative_difference,
        "relative_tolerance": tolerance,
        "status": "MATCH" if relative_difference <= tolerance else "REVIEW_REQUIRED",
    }
