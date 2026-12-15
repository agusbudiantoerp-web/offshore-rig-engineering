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
        "outer_diameter_m": od,
        "inner_diameter_m": id_,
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



def compare_inherited_rotary_inertia(
    mp_kg_m: float,
    properties: dict[str, float | str],
) -> dict[str, float | str | bool]:
    """Compare inherited annular I1/I2 expressions with layer-resolved moments.

    The notebook's expressions are I1=0.5*mp*(ro²+ri²) and
    I2=0.25*mp*(ro²+ri²). They are the polar/diametral moments for a
    homogeneous annular line-mass distribution. This diagnostic compares
    those expressions with the concentric layer-resolved moments supplied by
    decompose_pipe_mass_properties; it does not select a solver mass model.
    """
    try:
        mp = float(mp_kg_m)
        od = float(properties["outer_diameter_m"])
        id_ = float(properties["inner_diameter_m"])
        physical_polar = float(properties["polar_mass_moment_kg_m"])
        physical_diametral = float(properties["diametral_mass_moment_kg_m"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("mp and properties must contain finite mass and section-moment data") from exc
    values = (mp, od, id_, physical_polar, physical_diametral)
    if not all(math.isfinite(x) for x in values):
        raise ValueError("mp and rotary mass-property inputs must be finite")
    if mp <= 0.0 or not (od > id_ > 0.0):
        raise ValueError("mp must be positive and diameters must satisfy outer > inner > 0")
    if physical_polar <= 0.0 or physical_diametral <= 0.0:
        raise ValueError("layer-resolved rotary mass moments must be positive")

    radius_sum_sq = (od / 2.0) ** 2 + (id_ / 2.0) ** 2
    inherited_i1 = 0.5 * mp * radius_sum_sq
    inherited_i2 = 0.25 * mp * radius_sum_sq
    if not all(math.isfinite(x) for x in (radius_sum_sq, inherited_i1, inherited_i2)):
        raise ValueError("inherited rotary inertia expressions exceed finite numeric range")

    polar_error = abs(inherited_i1 - physical_polar) / physical_polar
    diametral_error = abs(inherited_i2 - physical_diametral) / physical_diametral
    if not math.isfinite(polar_error) or not math.isfinite(diametral_error):
        raise ValueError("rotary inertia comparison exceeds finite numeric range")
    return {
        "inherited_I1_polar_kg_m": inherited_i1,
        "inherited_I2_diametral_kg_m": inherited_i2,
        "layer_resolved_polar_kg_m": physical_polar,
        "layer_resolved_diametral_kg_m": physical_diametral,
        "polar_relative_error": polar_error,
        "diametral_relative_error": diametral_error,
        "status": "REVIEW_REQUIRED",
        "interpretation": "inherited annular moments compared with supplied concentric layer schedule; not solver approval",
    }


def compare_inherited_mass_parameter(
    mp_kg_m: float,
    properties: dict[str, float | str],
    *,
    relative_tolerance: float = 0.01,
) -> dict[str, float | bool | str]:
    """Compare an inherited scalar mass parameter with independent candidates.

    A match is a numerical compatibility observation, not provenance or
    engineering approval. The report explicitly flags that using a net
    submerged mass as structural inertia would omit displaced-fluid and
    added-mass treatment from the inertial model.
    """
    try:
        mp = float(mp_kg_m)
        tol = float(relative_tolerance)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("mp and relative_tolerance must be finite numbers") from exc
    if not math.isfinite(mp) or not math.isfinite(tol):
        raise ValueError("mp and relative_tolerance must be finite numbers")
    if mp <= 0.0 or tol < 0.0 or tol >= 1.0:
        raise ValueError("mp must be positive and tolerance must be in [0, 1)")
    required = ("structural_mass_kg_m", "total_physical_mass_kg_m", "net_submerged_mass_kg_m")
    candidates = {}
    for key in required:
        try:
            value = float(properties[key])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"properties must contain finite {key}") from exc
        if not math.isfinite(value) or value <= 0.0:
            raise ValueError(f"{key} must be finite and positive")
        candidates[key] = value

    def relative_error(value: float) -> float:
        return abs(mp - value) / value

    errors = {key: relative_error(value) for key, value in candidates.items()}
    if not all(math.isfinite(error) for error in errors.values()):
        raise ValueError("relative mass-property comparison exceeds finite numeric range")
    matches = {key: error <= tol for key, error in errors.items()}
    if matches["net_submerged_mass_kg_m"] and not matches["structural_mass_kg_m"]:
        interpretation = "numerically_matches_net_submerged_mass_not_structural_mass"
        inertia_warning = True
    elif matches["structural_mass_kg_m"]:
        interpretation = "numerically_compatible_with_structural_mass"
        inertia_warning = False
    else:
        interpretation = "no_candidate_mass_match_within_tolerance"
        inertia_warning = False

    return {
        "mp_kg_m": mp,
        "relative_tolerance": tol,
        "structural_mass_relative_error": errors["structural_mass_kg_m"],
        "physical_mass_relative_error": errors["total_physical_mass_kg_m"],
        "net_submerged_mass_relative_error": errors["net_submerged_mass_kg_m"],
        "matches_structural_mass": matches["structural_mass_kg_m"],
        "matches_physical_mass": matches["total_physical_mass_kg_m"],
        "matches_net_submerged_mass": matches["net_submerged_mass_kg_m"],
        "interpretation": interpretation,
        "potential_net_mass_used_as_inertia_warning": inertia_warning,
        "status": "REVIEW_REQUIRED",
    }
