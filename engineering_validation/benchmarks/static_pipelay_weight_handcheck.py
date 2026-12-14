"""Independent hand-check for static pipelay pipe/coating weight and buoyancy.

This benchmark intentionally stops before the legacy tension/stress equations.
It independently computes cross-sectional areas and mass/weight per unit length
from the stated dimensions and densities. It is not a full pipelay benchmark.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PipeWeightHandcheck:
    steel_area_mm2: float
    fbe_area_mm2: float
    concrete_area_mm2: float
    hydrodynamic_diameter_mm: float
    steel_mass_kg_per_m: float
    fbe_mass_kg_per_m: float
    concrete_mass_kg_per_m: float
    displaced_water_mass_kg_per_m: float
    air_weight_N_per_m: float
    submerged_weight_N_per_m: float


def calculate_pipe_weight_handcheck(
    *,
    steel_od_mm: float,
    wall_thickness_mm: float,
    fbe_thickness_mm: float,
    concrete_thickness_mm: float,
    steel_density_kg_m3: float,
    fbe_density_kg_m3: float,
    concrete_density_kg_m3: float,
    seawater_density_kg_m3: float,
    gravity_m_s2: float = 9.81,
    pi_value: float = 3.14,
) -> PipeWeightHandcheck:
    names = (
        "steel_od_mm", "wall_thickness_mm", "fbe_thickness_mm",
        "concrete_thickness_mm", "steel_density_kg_m3", "fbe_density_kg_m3",
        "concrete_density_kg_m3", "seawater_density_kg_m3", "gravity_m_s2",
        "pi_value",
    )
    values = (
        steel_od_mm, wall_thickness_mm, fbe_thickness_mm,
        concrete_thickness_mm, steel_density_kg_m3, fbe_density_kg_m3,
        concrete_density_kg_m3, seawater_density_kg_m3, gravity_m_s2, pi_value,
    )
    try:
        numeric = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("All hand-check inputs must be finite, representable numbers.") from exc
    if not all(math.isfinite(value) for value in numeric):
        raise ValueError("All hand-check inputs must be finite.")
    (
        steel_od_mm, wall_thickness_mm, fbe_thickness_mm,
        concrete_thickness_mm, steel_density_kg_m3, fbe_density_kg_m3,
        concrete_density_kg_m3, seawater_density_kg_m3, gravity_m_s2, pi_value,
    ) = numeric

    if steel_od_mm <= 0 or not 0 < wall_thickness_mm < steel_od_mm / 2:
        raise ValueError("Steel pipe geometry is invalid.")
    if min(fbe_thickness_mm, concrete_thickness_mm) < 0:
        raise ValueError("Coating thicknesses cannot be negative.")
    if min(steel_density_kg_m3, seawater_density_kg_m3, gravity_m_s2, pi_value) <= 0:
        raise ValueError("Densities, gravity and pi constant must be positive.")
    if fbe_thickness_mm > 0 and fbe_density_kg_m3 <= 0:
        raise ValueError("FBE density must be positive when FBE is present.")
    if concrete_thickness_mm > 0 and concrete_density_kg_m3 <= 0:
        raise ValueError("Concrete density must be positive when concrete is present.")

    try:
        steel_id_mm = steel_od_mm - 2.0 * wall_thickness_mm
        fbe_od_mm = steel_od_mm + 2.0 * fbe_thickness_mm
        hyd_od_mm = fbe_od_mm + 2.0 * concrete_thickness_mm

        # Factored annulus identities avoid subtracting nearly equal squared
        # diameters for thin walls/coatings: pi*t*(D-t) and pi*t*(D+t).
        steel_area = pi_value * wall_thickness_mm * (steel_od_mm - wall_thickness_mm)
        fbe_area = pi_value * fbe_thickness_mm * (steel_od_mm + fbe_thickness_mm)
        concrete_area = (
            pi_value * concrete_thickness_mm * (fbe_od_mm + concrete_thickness_mm)
        )

        # mm² -> m², multiplied by kg/m³ -> kg/m.
        steel_mass = steel_area / 1.0e6 * steel_density_kg_m3
        fbe_mass = fbe_area / 1.0e6 * fbe_density_kg_m3
        concrete_mass = concrete_area / 1.0e6 * concrete_density_kg_m3
        # Displaced water mass per metre = external circular area [m²] * rho [kg/m³].
        displaced_mass = pi_value / 4.0 * (hyd_od_mm / 1000.0) ** 2 * seawater_density_kg_m3

        air_weight = (steel_mass + fbe_mass + concrete_mass) * gravity_m_s2
        submerged_weight = (
            steel_mass + fbe_mass + concrete_mass - displaced_mass
        ) * gravity_m_s2
    except (ArithmeticError, ValueError) as exc:
        raise ValueError("Derived hand-check values exceed the supported numeric range.") from exc

    derived = (
        steel_id_mm, fbe_od_mm, hyd_od_mm, steel_area, fbe_area, concrete_area,
        steel_mass, fbe_mass, concrete_mass, displaced_mass, air_weight, submerged_weight,
    )
    if not all(math.isfinite(value) for value in derived):
        raise ValueError("Derived hand-check values exceed the supported numeric range.")

    return PipeWeightHandcheck(
        steel_area_mm2=steel_area,
        fbe_area_mm2=fbe_area,
        concrete_area_mm2=concrete_area,
        hydrodynamic_diameter_mm=hyd_od_mm,
        steel_mass_kg_per_m=steel_mass,
        fbe_mass_kg_per_m=fbe_mass,
        concrete_mass_kg_per_m=concrete_mass,
        displaced_water_mass_kg_per_m=displaced_mass,
        air_weight_N_per_m=air_weight,
        submerged_weight_N_per_m=submerged_weight,
    )
