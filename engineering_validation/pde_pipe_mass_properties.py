"""Parametric pipe mass-property decomposition for independent PDE model review.

This module is a diagnostic only. It does not feed or modify the inherited
PDE solver. Concentric, uniform layers and either empty or completely full
internal contents are assumed. Hydrodynamic added mass is reported separately
from physical material mass and static buoyancy.
"""
from __future__ import annotations

import math


def decompose_pipe_mass_properties(
    *,
    outer_diameter_m: float,
    inner_diameter_m: float,
    steel_density_kg_m3: float,
    water_density_kg_m3: float,
    coating_thickness_m: float = 0.0,
    coating_density_kg_m3: float = 0.0,
    contents_density_kg_m3: float = 0.0,
    contents_fill_fraction: float = 0.0,
    marine_growth_thickness_m: float = 0.0,
    marine_growth_density_kg_m3: float = 0.0,
    added_mass_coefficient_axial: float = 0.0,
    added_mass_coefficient_transverse: float = 0.0,
    gravity_m_s2: float = 9.80665,
) -> dict[str, float | str]:
    """Return separate material, displacement, buoyancy and added-mass terms.

    Added-mass coefficients are caller-supplied model inputs; no coefficient
    is inferred here. Partial internal filling is intentionally rejected
    because its eccentric fluid centroid/inertia requires a separate model.
    """
    raw = locals().copy()
    values: dict[str, float] = {}
    for name, value in raw.items():
        if name == "raw":
            continue
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"{name} must be a finite number") from exc
        if not math.isfinite(number):
            raise ValueError(f"{name} must be a finite number")
        values[name] = number

    od = values["outer_diameter_m"]
    id_ = values["inner_diameter_m"]
    rho_s = values["steel_density_kg_m3"]
    rho_w = values["water_density_kg_m3"]
    tc = values["coating_thickness_m"]
    rho_c = values["coating_density_kg_m3"]
    rho_i = values["contents_density_kg_m3"]
    fill = values["contents_fill_fraction"]
    tg = values["marine_growth_thickness_m"]
    rho_g = values["marine_growth_density_kg_m3"]
    ca_ax = values["added_mass_coefficient_axial"]
    ca_tr = values["added_mass_coefficient_transverse"]
    gravity = values["gravity_m_s2"]

    if not (od > id_ > 0.0):
        raise ValueError("diameters must satisfy outer > inner > 0")
    if rho_s <= 0.0 or rho_w <= 0.0 or gravity <= 0.0:
        raise ValueError("steel/water density and gravity must be positive")
    if min(tc, rho_c, rho_i, tg, rho_g, ca_ax, ca_tr) < 0.0:
        raise ValueError("layer dimensions, densities and added-mass coefficients must be non-negative")
    if fill not in (0.0, 1.0):
        raise ValueError("contents_fill_fraction must be 0 or 1; partial-fill geometry is not implemented")
    if tc > 0.0 and rho_c <= 0.0:
        raise ValueError("positive coating thickness requires positive coating density")
    if tg > 0.0 and rho_g <= 0.0:
        raise ValueError("positive marine-growth thickness requires positive marine-growth density")
    if fill == 1.0 and rho_i <= 0.0:
        raise ValueError("full contents requires positive contents density")

    rs = od / 2.0
    ri = id_ / 2.0
    rc = rs + tc
    rg = rc + tg
    pi = math.pi

    # Physical material layers (kg/m), with concentric section inertias.
    steel_area = pi * (rs * rs - ri * ri)
    coating_area = pi * (rc * rc - rs * rs)
    growth_area = pi * (rg * rg - rc * rc)
    contents_area = pi * ri * ri if fill == 1.0 else 0.0

    m_steel = steel_area * rho_s
    m_coating = coating_area * rho_c
    m_contents = contents_area * rho_i
    m_growth = growth_area * rho_g
    m_structural = m_steel
    m_physical = m_steel + m_coating + m_contents + m_growth

    def annulus_inertias(mass: float, r_outer: float, r_inner: float) -> tuple[float, float]:
        polar = 0.5 * mass * (r_outer * r_outer + r_inner * r_inner)
        diametral = 0.25 * mass * (r_outer * r_outer + r_inner * r_inner)
        return polar, diametral

    polar_terms = [
        annulus_inertias(m_steel, rs, ri)[0],
        annulus_inertias(m_coating, rc, rs)[0],
        annulus_inertias(m_growth, rg, rc)[0],
        annulus_inertias(m_contents, ri, 0.0)[0],
    ]
    diametral_terms = [
        annulus_inertias(m_steel, rs, ri)[1],
        annulus_inertias(m_coating, rc, rs)[1],
        annulus_inertias(m_growth, rg, rc)[1],
        annulus_inertias(m_contents, ri, 0.0)[1],
    ]
    i_polar = sum(polar_terms)
    i_diametral = sum(diametral_terms)

    displaced_area = pi * rg * rg
    displaced_water_mass = rho_w * displaced_area
    net_submerged_mass = m_physical - displaced_water_mass
    net_submerged_weight = net_submerged_mass * gravity
    added_mass_axial = ca_ax * displaced_water_mass
    added_mass_transverse = ca_tr * displaced_water_mass

    derived = (
        steel_area, coating_area, growth_area, contents_area, m_steel,
        m_coating, m_contents, m_growth, m_structural, m_physical,
        i_polar, i_diametral, displaced_area, displaced_water_mass,
        net_submerged_mass, net_submerged_weight, added_mass_axial,
        added_mass_transverse,
    )
    if not all(math.isfinite(x) for x in derived):
        raise ValueError("derived pipe mass properties exceed finite numeric range")

    return {
        "steel_mass_kg_m": m_steel,
        "coating_mass_kg_m": m_coating,
        "contents_mass_kg_m": m_contents,
        "marine_growth_mass_kg_m": m_growth,
        "structural_mass_kg_m": m_structural,
        "pipe_and_coating_mass_kg_m": m_steel + m_coating,
        "total_physical_mass_kg_m": m_physical,
        "polar_mass_moment_kg_m": i_polar,
        "diametral_mass_moment_kg_m": i_diametral,
        "displaced_area_m2": displaced_area,
        "displaced_water_mass_kg_m": displaced_water_mass,
        "net_submerged_mass_kg_m": net_submerged_mass,
        "net_submerged_weight_n_m": net_submerged_weight,
        "added_mass_axial_kg_m": added_mass_axial,
        "added_mass_transverse_kg_m": added_mass_transverse,
        "added_mass_is_separate": "true",
        "scope": "concentric uniform layers; empty or fully filled contents; diagnostic only",
    }
