"""Preliminary 2D beam-column geometric stiffness kernel.

The returned matrix uses local bending DOFs [v_i, rz_i, v_j, rz_j].
Axial force is signed: tension is positive and compression is negative.
The tangent contribution is K_t = K_elastic + K_geometric.

This is an element kernel only. It is NOT a complete second-order solver:
no equilibrium iteration, load stepping, imperfection, residual stress,
member stability check, or 3D frame assembly is provided here.
"""
from __future__ import annotations

import math
import numpy as np


def beam_column_geometric_stiffness_2d(
    length_m: float,
    axial_force_N: float,
) -> np.ndarray:
    """Return the 4x4 cubic-Hermite beam-column geometric stiffness matrix.

    Positive axial force (tension) is stabilizing; negative axial force
    (compression) contributes negative geometric stiffness.
    """
    try:
        length = float(length_m)
        axial = float(axial_force_N)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Length and axial force must be finite numeric values.") from exc
    if not math.isfinite(length) or length <= 0.0:
        raise ValueError("length_m must be finite and positive.")
    if not math.isfinite(axial):
        raise ValueError("axial_force_N must be finite.")
    coefficient = axial / (30.0 * length)
    matrix = coefficient * np.array([
        [36.0, 3.0*length, -36.0, 3.0*length],
        [3.0*length, 4.0*length**2, -3.0*length, -length**2],
        [-36.0, -3.0*length, 36.0, -3.0*length],
        [3.0*length, -length**2, -3.0*length, 4.0*length**2],
    ], dtype=float)
    return matrix


def pinned_pinned_euler_buckling_benchmark(
    elastic_modulus_pa: float = 200.0e9,
    second_moment_m4: float = 8.0e-5,
    length_m: float = 3.0,
    element_counts: tuple[int, ...] = (1, 2, 4, 8),
) -> dict:
    """Mesh-refined 2D beam-column eigenvalue benchmark vs Euler's pinned-column load.

    Each node has [lateral displacement, rotation]. End lateral translations
    are restrained and end rotations remain free (pinned-pinned). The smallest
    positive eigenvalue of K_elastic q = P_cr K_geometric(unit compression) q
    is compared with pi**2 E I / L**2.

    This benchmark verifies this element's linearized geometric stiffness
    formulation only; it is not a general structural buckling solver.
    """
    try:
        E = float(elastic_modulus_pa)
        I = float(second_moment_m4)
        length = float(length_m)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("E, I and length must be finite numeric values.") from exc
    if not all(math.isfinite(x) and x > 0.0 for x in (E, I, length)):
        raise ValueError("E, I and length must be finite and positive.")
    if not isinstance(element_counts, (tuple, list)) or not element_counts:
        raise ValueError("element_counts must be a nonempty tuple or list of positive integers.")
    counts = []
    for value in element_counts:
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < 1:
            raise ValueError("Every element count must be a positive integer.")
        counts.append(int(value))
    if len(set(counts)) != len(counts):
        raise ValueError("element_counts must not contain duplicates.")

    analytical = math.pi**2 * E * I / length**2
    rows = []
    for count in counts:
        le = length / count
        ndof = 2 * (count + 1)
        elastic = np.zeros((ndof, ndof), dtype=float)
        geometric_unit = np.zeros_like(elastic)
        ke = (E * I / le**3) * np.array([
            [12.0, 6.0*le, -12.0, 6.0*le],
            [6.0*le, 4.0*le**2, -6.0*le, 2.0*le**2],
            [-12.0, -6.0*le, 12.0, -6.0*le],
            [6.0*le, 2.0*le**2, -6.0*le, 4.0*le**2],
        ])
        kg_unit = beam_column_geometric_stiffness_2d(le, 1.0)
        for element in range(count):
            dofs = [2*element, 2*element+1, 2*element+2, 2*element+3]
            elastic[np.ix_(dofs, dofs)] += ke
            geometric_unit[np.ix_(dofs, dofs)] += kg_unit
        # Pinned ends: zero lateral displacement, free end rotations.
        restrained = {0, 2*count}
        free = np.array([i for i in range(ndof) if i not in restrained], dtype=int)
        kf = elastic[np.ix_(free, free)]
        gf = geometric_unit[np.ix_(free, free)]
        try:
            eigenvalues = np.linalg.eigvals(np.linalg.solve(gf, kf))
        except np.linalg.LinAlgError as exc:
            raise ValueError("Buckling benchmark geometric matrix is singular.") from exc
        candidates = [float(v.real) for v in eigenvalues
                      if abs(float(v.imag)) <= 1e-8 * max(1.0, abs(float(v.real)))
                      and math.isfinite(float(v.real)) and float(v.real) > 0.0]
        if not candidates:
            raise ValueError("No positive real buckling eigenvalue was found.")
        critical = min(candidates)
        error = abs(critical - analytical) / analytical
        rows.append({
            "element_count": count,
            "critical_load_N": critical,
            "analytical_euler_load_N": analytical,
            "relative_error": error,
        })
    errors = [row["relative_error"] for row in rows]
    return {
        "benchmark": "PINNED_PINNED_EULER_COLUMN_GEOMETRIC_STIFFNESS",
        "reference": "P_CR = PI^2 E I / L^2",
        "analytical_critical_load_N": analytical,
        "mesh_results": rows,
        "error_reduces_with_refinement": all(b <= a for a, b in zip(errors, errors[1:])),
        "finest_mesh_relative_error": errors[-1],
        "engineering_status": "REVIEW REQUIRED",
        "note": (
            "Linearized elastic beam-column eigenvalue benchmark only. "
            "Not a general buckling design check; imperfections, residual stress, "
            "material nonlinearity and frame-level stability are excluded."
        ),
    }
