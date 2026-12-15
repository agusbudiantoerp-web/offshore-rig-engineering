"""Circular stinger chord/arc geometry utility."""
from __future__ import annotations

import math


def calculate_stinger_geometry(radius_m: float, chord_m: float) -> dict:
    """Calculate central angle, arc length and sagitta from radius and chord."""
    for name, value in (("radius_m", radius_m), ("chord_m", chord_m)):
        if not math.isfinite(float(value)):
            raise ValueError(f"{name} must be finite.")
    if radius_m <= 0 or chord_m <= 0:
        raise ValueError("Stinger radius and chord must be positive.")
    if chord_m > 2.0 * radius_m:
        raise ValueError("Chord cannot exceed the stinger diameter (2R).")

    half_chord = chord_m / 2.0
    root = math.sqrt(max(0.0, radius_m**2 - half_chord**2))
    central_angle_rad = 2.0 * math.asin(half_chord / radius_m)
    return {
        "radius_m": radius_m,
        "chord_m": chord_m,
        "central_angle_rad": central_angle_rad,
        "central_angle_deg": math.degrees(central_angle_rad),
        "arc_length_m": radius_m * central_angle_rad,
        "sagitta_m": radius_m - root,
        "units": {"angle": "deg", "length": "m"},
        "calculation_basis": "Ideal circular arc defined by radius and chord.",
        "notice": "Does not represent roller offsets, articulated stinger joints, deflection or structural adequacy.",
    }
