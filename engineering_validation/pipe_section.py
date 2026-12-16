"""Independent pipe cross-section, coating and buoyancy calculations.

All dimensions are supplied in mm and converted internally to SI. This module
is a transparent geometry/weight utility; it does not modify or validate the
inherited static-pipelay solver.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class PipeSectionInputs:
    steel_od_mm: float
    steel_wall_thickness_mm: float
    steel_density_kg_m3: float
    fbe_thickness_mm: float = 0.0
    fbe_density_kg_m3: float = 1300.0
    concrete_thickness_mm: float = 0.0
    concrete_density_kg_m3: float = 2250.0
    seawater_density_kg_m3: float = 1025.0


def calculate_pipe_section(data: PipeSectionInputs) -> dict:
    """Return annular areas, masses and signed submerged weight per unit length."""
    raw_values = asdict(data)
    values = {}
    for name, value in raw_values.items():
        try:
            numeric = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{name} must be a finite number.") from None
        if not math.isfinite(numeric):
            raise ValueError(f"{name} must be a finite number.")
        values[name] = numeric

    if values["steel_od_mm"] <= 0 or values["steel_wall_thickness_mm"] <= 0:
        raise ValueError("Steel OD and wall thickness must be positive.")
    if values["steel_wall_thickness_mm"] >= values["steel_od_mm"] / 2:
        raise ValueError("Steel wall thickness must be less than half the steel OD.")
    if min(values["fbe_thickness_mm"], values["concrete_thickness_mm"]) < 0:
        raise ValueError("Coating thicknesses cannot be negative.")
    if min(values["steel_density_kg_m3"], values["seawater_density_kg_m3"]) <= 0:
        raise ValueError("Steel and seawater densities must be positive.")
    if values["fbe_thickness_mm"] > 0 and values["fbe_density_kg_m3"] <= 0:
        raise ValueError("FBE density must be positive when FBE thickness is non-zero.")
    if values["concrete_thickness_mm"] > 0 and values["concrete_density_kg_m3"] <= 0:
        raise ValueError("Concrete density must be positive when concrete thickness is non-zero.")
    if min(values["fbe_density_kg_m3"], values["concrete_density_kg_m3"]) < 0:
        raise ValueError("Coating densities cannot be negative.")

    mm_to_m = 1e-3
    od = values["steel_od_mm"] * mm_to_m
    id_ = (values["steel_od_mm"] - 2.0 * values["steel_wall_thickness_mm"]) * mm_to_m
    fbe_od = (values["steel_od_mm"] + 2.0 * values["fbe_thickness_mm"]) * mm_to_m
    coated_od = (values["steel_od_mm"] + 2.0 * values["fbe_thickness_mm"]
                 + 2.0 * values["concrete_thickness_mm"]) * mm_to_m

    steel_area = math.pi / 4.0 * (od**2 - id_**2)
    fbe_area = math.pi / 4.0 * (fbe_od**2 - od**2)
    concrete_area = math.pi / 4.0 * (coated_od**2 - fbe_od**2)
    displacement_area = math.pi / 4.0 * coated_od**2

    steel_mass = steel_area * values["steel_density_kg_m3"]
    fbe_mass = fbe_area * values["fbe_density_kg_m3"]
    concrete_mass = concrete_area * values["concrete_density_kg_m3"]
    dry_mass = steel_mass + fbe_mass + concrete_mass
    displaced_water_mass = displacement_area * values["seawater_density_kg_m3"]
    submerged_mass = dry_mass - displaced_water_mass
    g = 9.80665

    return {
        "units": {
            "diameter": "m", "area": "m2", "mass_per_length": "kg/m",
            "weight_per_length": "N/m",
        },
        "steel_id_m": id_,
        "steel_od_m": od,
        "coated_od_m": coated_od,
        "steel_area_m2": steel_area,
        "fbe_area_m2": fbe_area,
        "concrete_area_m2": concrete_area,
        "displacement_area_m2": displacement_area,
        "steel_mass_kg_per_m": steel_mass,
        "fbe_mass_kg_per_m": fbe_mass,
        "concrete_mass_kg_per_m": concrete_mass,
        "dry_mass_kg_per_m": dry_mass,
        "displaced_water_mass_kg_per_m": displaced_water_mass,
        "submerged_mass_kg_per_m": submerged_mass,
        "weight_air_N_per_m": dry_mass * g,
        "buoyancy_N_per_m": displaced_water_mass * g,
        "submerged_weight_N_per_m": submerged_mass * g,
        "buoyancy_state": (
            "NEGATIVELY_BUOYANT" if submerged_mass > 1e-9
            else "BUOYANT" if submerged_mass < -1e-9
            else "NEAR_NEUTRAL"
        ),
        "calculation_basis": "Concentric circular annuli; seawater displacement uses total coated OD.",
        "notices": [
            "Excludes contents, internal fluid, corrosion allowance, anodes, field joints and local appurtenances.",
            "Uses standard pi and g=9.80665 m/s2; values are independent of legacy solver constants.",
            "Geometry and mass outputs are preliminary and require project-specific verification.",
        ],
    }
