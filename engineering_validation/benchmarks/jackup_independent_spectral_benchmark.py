"""Independent jack-up PM -> Morison inertia -> SDOF spectral benchmark.

Reference-only implementation. FPS units are used to match the reviewed notebook:
length ft, time s, force lb, mass slug, density slug/ft^3, angular frequency rad/s.
No production solver or notebook is imported or called.
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np
from scipy.integrate import simpson


def pm_elevation_spectrum(
    omega: np.ndarray | float, *, gravity: float, hs_parameter_m: float
) -> np.ndarray | float:
    """Inherited angular-frequency PM form; returns ft^2/(rad/s).

    The empirical B=3.11/Hs_m^2 convention is retained exactly as documented
    in the reviewed notebook. This function does not convert Hs to feet.
    """
    w = np.asarray(omega, dtype=float)
    if not np.isfinite(w).all() or np.any(w <= 0):
        raise ValueError("omega must be finite and positive.")
    if not math.isfinite(gravity) or gravity <= 0:
        raise ValueError("gravity must be finite and positive.")
    if not math.isfinite(hs_parameter_m) or hs_parameter_m <= 0:
        raise ValueError("hs_parameter_m must be finite and positive.")
    b = 3.11 / hs_parameter_m**2
    out = 0.0081 * gravity**2 / w**5 * np.exp(-b / w**4)
    return float(out) if np.ndim(omega) == 0 else out


def full_depth_morison_force_per_elevation(
    omega: np.ndarray | float, *, wave_number: np.ndarray | float,
    rho_mass: float, diameter: float, cm: float, leg_count: int = 1,
) -> np.ndarray | float:
    """|F(omega)/eta(omega)| for coherent vertical fixed cylinders.

    Integrates rho*Cm*A*du/dt from seabed to SWL under linear Airy kinematics:
    integral(cosh(k(z+h))/sinh(kh), dz) = 1/k.
    Result is lb/ft when inputs use FPS units. A finite-depth wave-number
    array is required; no deep-water approximation is silently substituted.
    """
    w, k = np.broadcast_arrays(np.asarray(omega, float), np.asarray(wave_number, float))
    if not np.isfinite(w).all() or not np.isfinite(k).all():
        raise ValueError("omega and wave_number must be finite.")
    if np.any(w <= 0) or np.any(k <= 0):
        raise ValueError("omega and wave_number must be positive.")
    if not all(math.isfinite(v) and v > 0 for v in (rho_mass, diameter, cm)):
        raise ValueError("rho_mass, diameter and cm must be finite and positive.")
    if not isinstance(leg_count, int) or leg_count < 1:
        raise ValueError("leg_count must be a positive integer.")
    out = leg_count * rho_mass * cm * (math.pi * diameter**2 / 4) * w**2 / k
    return float(out) if np.ndim(omega) == 0 and np.ndim(wave_number) == 0 else out


def sdof_x_over_eta(
    omega: np.ndarray | float, force_per_elevation: np.ndarray | float,
    *, mass: float, stiffness: float, damping: float,
) -> np.ndarray | complex:
    """Complex displacement/elevation transfer under harmonic force."""
    w, force = np.broadcast_arrays(np.asarray(omega, float), np.asarray(force_per_elevation, float))
    if not np.isfinite(w).all() or not np.isfinite(force).all():
        raise ValueError("frequency and force transfer must be finite.")
    if np.any(w <= 0) or not all(math.isfinite(v) for v in (mass, stiffness, damping)):
        raise ValueError("SDOF parameters must be finite and frequency positive.")
    if mass <= 0 or stiffness <= 0 or damping < 0:
        raise ValueError("mass/stiffness must be positive and damping nonnegative.")
    out = force / (stiffness - mass * w**2 + 1j * damping * w)
    return complex(out) if np.ndim(omega) == 0 and np.ndim(force_per_elevation) == 0 else out


def integrate_spectral_variance(
    omega: np.ndarray, response_spectrum: np.ndarray, *, one_sided_factor: float = 1.0
) -> float:
    """Integrate a one-sided angular-frequency spectrum over its supplied band."""
    w = np.asarray(omega, float)
    s = np.asarray(response_spectrum, float)
    if w.ndim != 1 or s.shape != w.shape or w.size < 3:
        raise ValueError("omega and spectrum must be matching 1-D arrays (>=3 points).")
    if not np.isfinite(w).all() or not np.isfinite(s).all() or np.any(s < 0):
        raise ValueError("spectrum inputs must be finite and nonnegative.")
    if np.any(np.diff(w) <= 0) or not math.isfinite(one_sided_factor) or one_sided_factor <= 0:
        raise ValueError("omega must increase and spectral factor must be positive.")
    return float(one_sided_factor * simpson(s, x=w))


def independent_jackup_benchmark(
    *, hs_parameter_m: float = 15.0, gravity: float = 32.2,
    rho_weight: float = 64.3, diameter: float = 12.0, cm: float = 2.0,
    mass: float = 4.42e5, stiffness: float = 8.18e5,
    damping: float = 6.01e4, omega_min: float = 0.16,
    omega_max: float = 1.6, points: int = 20001, leg_count: int = 1,
) -> dict[str, float]:
    """Return independent and inherited-formula spectral integrals side by side.

    The inherited expression is reproduced only for diagnosis, not endorsed.
    The inherited integral's factor 2 is retained as a separate comparison.
    """
    if points < 3 or omega_min <= 0 or omega_max <= omega_min:
        raise ValueError("invalid integration grid.")
    w = np.linspace(omega_min, omega_max, points)
    # Solve finite-depth dispersion at each omega is intentionally not guessed:
    # caller supplies the exact depth via k(omega) in the lower-level functions.
    # This benchmark uses the notebook's deep-water relation only when declared
    # explicitly by k=omega^2/g; replace with finite-depth k for project water depth.
    k = w**2 / gravity
    s_eta = pm_elevation_spectrum(w, gravity=gravity, hs_parameter_m=hs_parameter_m)
    rho_mass = rho_weight / gravity
    hf_eta = full_depth_morison_force_per_elevation(
        w, wave_number=k, rho_mass=rho_mass, diameter=diameter, cm=cm,
        leg_count=leg_count,
    )
    h_x_eta = sdof_x_over_eta(
        w, hf_eta, mass=mass, stiffness=stiffness, damping=damping
    )
    s_x = np.abs(h_x_eta)**2 * s_eta
    variance = integrate_spectral_variance(w, s_x)

    # Exact inherited notebook structure: G=(3*pi/8*rho_mass*D^2*CM)^2,
    # then integral 2*G*S_eta/|K-Mw^2+iCw|^2 dω.
    g_omega2 = (3 * math.pi / 8 * rho_mass * diameter**2 * cm)**2
    dyn_sq = (stiffness - mass*w**2)**2 + (damping*w)**2
    inherited_integrand = 2 * g_omega2 * s_eta / dyn_sq
    inherited_variance = integrate_spectral_variance(w, inherited_integrand)
    return {
        "variance_x_ft2": variance,
        "sigma_x_ft": math.sqrt(variance),
        "three_sigma_x_ft": 3 * math.sqrt(variance),
        "inherited_integral_numeric": inherited_variance,
        "inherited_integral_sqrt_numeric": math.sqrt(inherited_variance),
        "frequency_band_rad_s": omega_max - omega_min,
        "grid_points": float(points),
        "leg_count_assumption": float(leg_count),
    }


def finite_depth_wave_number(
    omega: np.ndarray | float, *, water_depth: float, gravity: float = 32.2,
    tolerance: float = 1e-12, max_iterations: int = 100,
) -> np.ndarray | float:
    """Solve omega²=g*k*tanh(k*h) for positive k by bisection.

    All inputs use one consistent length/time system (FPS for this module).
    water_depth is mandatory: no deep-water substitution is made.
    """
    w = np.asarray(omega, dtype=float)
    if not np.isfinite(w).all() or np.any(w <= 0):
        raise ValueError("omega must be finite and positive.")
    if not math.isfinite(water_depth) or water_depth <= 0:
        raise ValueError("water_depth must be finite and positive.")
    if not math.isfinite(gravity) or gravity <= 0 or tolerance <= 0 or max_iterations < 1:
        raise ValueError("invalid dispersion solver controls.")
    flat = w.reshape(-1)
    roots = np.empty_like(flat)
    for i, wi in enumerate(flat):
        target = wi * wi / gravity
        lo = 0.0
        hi = max(target + 1.0 / water_depth, 2.0 * target, 1.0 / water_depth)
        while math.tanh(hi * water_depth) * hi < target:
            hi *= 2.0
        for _ in range(max_iterations):
            mid = 0.5 * (lo + hi)
            residual = mid * math.tanh(mid * water_depth) - target
            if abs(residual) <= tolerance * max(target, 1.0):
                break
            if residual > 0:
                hi = mid
            else:
                lo = mid
        else:
            raise RuntimeError("finite-depth dispersion solver did not converge.")
        roots[i] = mid
    result = roots.reshape(w.shape)
    return float(result) if np.ndim(omega) == 0 else result


def independent_jackup_finite_depth_benchmark(
    *, water_depth_ft: float, hs_parameter_m: float = 15.0,
    gravity: float = 32.2, rho_weight: float = 64.3,
    diameter: float = 12.0, cm: float = 2.0,
    mass: float = 4.42e5, stiffness: float = 8.18e5,
    damping: float = 6.01e4, omega_min: float = 0.16,
    omega_max: float = 1.6, points: int = 20001, leg_count: int = 1,
) -> dict[str, float]:
    """Finite-depth PM/Morison/SDOF benchmark; requires water depth in ft."""
    if not math.isfinite(water_depth_ft) or water_depth_ft <= 0:
        raise ValueError("water_depth_ft is mandatory and must be positive.")
    if points < 3 or omega_min <= 0 or omega_max <= omega_min:
        raise ValueError("invalid integration grid.")
    w = np.linspace(omega_min, omega_max, points)
    k = finite_depth_wave_number(w, water_depth=water_depth_ft, gravity=gravity)
    s_eta = pm_elevation_spectrum(w, gravity=gravity, hs_parameter_m=hs_parameter_m)
    rho_mass = rho_weight / gravity
    hf_eta = full_depth_morison_force_per_elevation(
        w, wave_number=k, rho_mass=rho_mass, diameter=diameter, cm=cm,
        leg_count=leg_count,
    )
    h_x_eta = sdof_x_over_eta(w, hf_eta, mass=mass, stiffness=stiffness, damping=damping)
    s_x = np.abs(h_x_eta)**2 * s_eta
    variance = integrate_spectral_variance(w, s_x)
    return {
        "water_depth_ft": float(water_depth_ft),
        "variance_x_ft2": variance,
        "sigma_x_ft": math.sqrt(variance),
        "three_sigma_x_ft": 3.0 * math.sqrt(variance),
        "frequency_band_rad_s": omega_max - omega_min,
        "grid_points": float(points),
        "wave_number_min_ft_inv": float(k.min()),
        "wave_number_max_ft_inv": float(k.max()),
        "dispersion_max_abs_residual": float(np.max(np.abs(gravity*k*np.tanh(k*water_depth_ft)-w*w))),
    }
