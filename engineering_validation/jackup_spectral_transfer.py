"""Isolated linear-wave/Morison transfer diagnostics for jack-up members.

This module is a reference derivation only. It is not wired into the production
solver or reviewed notebook.
"""
from __future__ import annotations

import math


def morison_inertia_transfer_per_elevation(
    omega_rad_s: float,
    wave_number_rad_per_length: float,
    fluid_mass_density: float,
    diameter: float,
    inertia_coefficient: float,
    *,
    leg_count: int = 1,
) -> float:
    """Return total horizontal inertia-force amplitude per wave-elevation amplitude.

    Assumptions: linear Airy waves; a vertical, fixed, constant-diameter
    cylinder; full water-column integration from seabed to still-water level;
    constant CM; and coherent, in-phase legs. The result has units force/length
    (e.g. lb/ft when all inputs use the FPS system).

    Integral used:
      int[-h,0] cosh(k(z+h))/sinh(kh) dz = 1/k
    so H_F_eta = N rho CM (pi D^2/4) omega^2/k.
    """
    values = (
        omega_rad_s, wave_number_rad_per_length, fluid_mass_density,
        diameter, inertia_coefficient,
    )
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("Morison transfer inputs must be finite.")
    if min(omega_rad_s, wave_number_rad_per_length, fluid_mass_density,
           diameter, inertia_coefficient) <= 0 or leg_count < 1:
        raise ValueError("Morison transfer inputs and leg_count must be positive.")
    return (
        leg_count * fluid_mass_density * inertia_coefficient
        * math.pi * diameter**2 / 4.0
        * omega_rad_s**2 / wave_number_rad_per_length
    )


def sdof_displacement_transfer_from_elevation(
    force_transfer_per_elevation: float,
    omega_rad_s: float,
    mass: float,
    stiffness: float,
    damping: float,
) -> complex:
    """Complex X/eta transfer for a force-driven linear SDOF oscillator."""
    values = (force_transfer_per_elevation, omega_rad_s, mass, stiffness, damping)
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("SDOF transfer inputs must be finite.")
    if omega_rad_s <= 0 or mass <= 0 or stiffness <= 0 or damping < 0:
        raise ValueError("Invalid SDOF transfer domain.")
    return force_transfer_per_elevation / complex(
        stiffness - mass * omega_rad_s**2, damping * omega_rad_s
    )
