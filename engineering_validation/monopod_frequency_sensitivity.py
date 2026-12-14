"""Quantify frequency sensitivity of inherited monopod soil-fit coefficients."""
from __future__ import annotations
from .monopod_soil_stiffness_domain import validate_soil_stiffness_frequency


def compare_soil_fit_frequencies(reference_omega_rad_s: float, comparison_omega_rad_s: float) -> dict[str, float]:
    """Return fit factors and relative coefficient changes vs. a reference frequency."""
    reference = validate_soil_stiffness_frequency(reference_omega_rad_s)
    comparison = validate_soil_stiffness_frequency(comparison_omega_rad_s)
    return {
        "reference_omega_rad_s": float(reference_omega_rad_s),
        "comparison_omega_rad_s": float(comparison_omega_rad_s),
        "k1_reference_factor": reference[0],
        "k1_comparison_factor": comparison[0],
        "k1_relative_change_percent": (comparison[0] / reference[0] - 1.0) * 100.0,
        "k_theta_reference_factor": reference[1],
        "k_theta_comparison_factor": comparison[1],
        "k_theta_relative_change_percent": (comparison[1] / reference[1] - 1.0) * 100.0,
    }
