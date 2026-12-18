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



def cantilever_beam_column_tip_load_benchmark(
    elastic_modulus_pa: float = 200.0e9,
    second_moment_m4: float = 8.0e-5,
    length_m: float = 3.0,
    axial_force_N: float = -1.0e6,
    lateral_tip_load_N: float = 1.0e3,
) -> dict:
    """Verify one Hermite beam-column element against an exact cantilever solution.

    Axial force follows the module convention (compression is negative).
    A positive lateral tip load acts in the local positive-v direction.
    The exact reference is the linear-elastic beam-column ODE solution for
    a prismatic cantilever under constant compression and a tip force:
        delta = Q/P * (tan(k L)/k - L), k = sqrt(P/(E I)),
    where P = -axial_force_N > 0. The case must remain below the first
    cantilever elastic critical load (k L < pi/2).

    This is a one-element verification benchmark, not a general P-Delta
    equilibrium solver or a design resistance check.
    """
    try:
        E = float(elastic_modulus_pa)
        I = float(second_moment_m4)
        length = float(length_m)
        axial = float(axial_force_N)
        lateral = float(lateral_tip_load_N)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Benchmark inputs must be finite numeric values.") from exc
    if not all(math.isfinite(value) and value > 0.0 for value in (E, I, length)):
        raise ValueError("E, I and length must be finite and positive.")
    if not math.isfinite(axial) or axial >= 0.0:
        raise ValueError("axial_force_N must be finite and negative (compression).")
    if not math.isfinite(lateral) or lateral == 0.0:
        raise ValueError("lateral_tip_load_N must be finite and nonzero.")

    compression = -axial
    wave_number = math.sqrt(compression / (E * I))
    stability_parameter = wave_number * length
    if stability_parameter >= math.pi / 2.0:
        raise ValueError(
            "Compression must remain below the first cantilever Euler critical load."
        )

    elastic = (E * I / length**3) * np.array([
        [12.0, 6.0*length, -12.0, 6.0*length],
        [6.0*length, 4.0*length**2, -6.0*length, 2.0*length**2],
        [-12.0, -6.0*length, 12.0, -6.0*length],
        [6.0*length, 2.0*length**2, -6.0*length, 4.0*length**2],
    ], dtype=float)
    geometric = beam_column_geometric_stiffness_2d(length, axial)
    tangent = elastic + geometric
    # Cantilever root fixed: v_i = theta_i = 0; tip v_j and theta_j free.
    free = np.array([2, 3], dtype=int)
    load = np.array([lateral, 0.0], dtype=float)
    try:
        tip_dofs = np.linalg.solve(tangent[np.ix_(free, free)], load)
    except np.linalg.LinAlgError as exc:
        raise ValueError("One-element beam-column tangent is singular.") from exc

    exact = (lateral / compression) * (
        math.tan(stability_parameter) / wave_number - length
    )
    numerical = float(tip_dofs[0])
    relative_error = abs(numerical - exact) / abs(exact)
    return {
        "benchmark": "ONE_ELEMENT_CANTILEVER_BEAM_COLUMN_TIP_LOAD",
        "element_count": 1,
        "axial_force_N": axial,
        "lateral_tip_load_N": lateral,
        "stability_parameter_kL": stability_parameter,
        "numerical_tip_deflection_m": numerical,
        "analytical_tip_deflection_m": exact,
        "relative_error": relative_error,
        "engineering_status": "REVIEW REQUIRED",
        "reference": "delta = Q/P * (tan(kL)/k - L), k = sqrt(P/(E I))",
        "note": (
            "Single-element linearized beam-column tangent benchmark against "
            "the exact prismatic cantilever beam-column solution. It does not "
            "perform load stepping, nonlinear equilibrium iteration, "
            "imperfection analysis, or code-based member design."
        ),
    }


def cantilever_beam_column_sensitivity_sweep(
    elastic_modulus_pa: float = 200.0e9,
    second_moment_m4: float = 8.0e-5,
    length_m: float = 3.0,
    lateral_tip_load_N: float = 1.0e3,
    compression_ratios: tuple[float, ...] = (0.0, 0.1, 0.5, 0.9, 0.95, 0.98, 0.99, 0.995),
    element_counts: tuple[int, ...] = (1, 2, 4, 8, 16),
) -> dict:
    """Sweep cantilever tip deflection from zero compression to near Euler load.

    Compression ratios are P/P_cr for the cantilever's first elastic critical
    load P_cr = pi^2 E I / (4 L^2). Each mesh uses cubic-Hermite Euler-
    Bernoulli elements with K_t = K_e + K_g. Results are compared with the
    exact constant-compression beam-column solution. This is a benchmark,
    not a general nonlinear frame equilibrium solver.
    """
    try:
        E, I, length, lateral = map(
            float, (elastic_modulus_pa, second_moment_m4, length_m, lateral_tip_load_N)
        )
        ratios = tuple(float(value) for value in compression_ratios)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Sweep inputs must be finite numeric values.") from exc
    if not all(math.isfinite(value) and value > 0.0 for value in (E, I, length)):
        raise ValueError("E, I and length must be finite and positive.")
    if not math.isfinite(lateral) or lateral == 0.0:
        raise ValueError("lateral_tip_load_N must be finite and nonzero.")
    if not ratios or any(not math.isfinite(value) or value < 0.0 or value >= 1.0
                         for value in ratios):
        raise ValueError("Compression ratios must be finite and in [0, 1).")
    if len(set(ratios)) != len(ratios):
        raise ValueError("Compression ratios must not contain duplicates.")
    if not isinstance(element_counts, (tuple, list)) or not element_counts:
        raise ValueError("element_counts must be a nonempty tuple or list.")
    counts = []
    for value in element_counts:
        if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or value < 1:
            raise ValueError("Every element count must be a positive integer.")
        counts.append(int(value))
    if len(set(counts)) != len(counts):
        raise ValueError("element_counts must not contain duplicates.")

    critical_load = math.pi**2 * E * I / (4.0 * length**2)
    linear_deflection = lateral * length**3 / (3.0 * E * I)
    rows = []
    for ratio in ratios:
        compression = ratio * critical_load
        if ratio == 0.0:
            exact = linear_deflection
        else:
            wave_number = math.sqrt(compression / (E * I))
            exact = (lateral / compression) * (
                math.tan(wave_number * length) / wave_number - length
            )
        mesh_rows = []
        for count in counts:
            le = length / count
            ndof = 2 * (count + 1)
            tangent = np.zeros((ndof, ndof), dtype=float)
            elastic_local = (E * I / le**3) * np.array([
                [12.0, 6.0*le, -12.0, 6.0*le],
                [6.0*le, 4.0*le**2, -6.0*le, 2.0*le**2],
                [-12.0, -6.0*le, 12.0, -6.0*le],
                [6.0*le, 2.0*le**2, -6.0*le, 4.0*le**2],
            ], dtype=float)
            geometric_local = beam_column_geometric_stiffness_2d(le, -compression)
            for element in range(count):
                dofs = [2*element, 2*element+1, 2*element+2, 2*element+3]
                tangent[np.ix_(dofs, dofs)] += elastic_local + geometric_local
            free = np.arange(2, ndof)
            force = np.zeros(ndof, dtype=float)
            force[-2] = lateral
            try:
                displacement = np.linalg.solve(
                    tangent[np.ix_(free, free)], force[free]
                )
            except np.linalg.LinAlgError as exc:
                raise ValueError(
                    "Beam-column tangent became singular below the stated critical load."
                ) from exc
            tip = float(displacement[-2])
            mesh_rows.append({
                "element_count": count,
                "tip_deflection_m": tip,
                "relative_error": abs(tip - exact) / abs(exact),
            })
        rows.append({
            "compression_ratio": ratio,
            "compression_force_N": -compression,
            "analytical_tip_deflection_m": exact,
            "amplification_vs_zero_compression": exact / linear_deflection,
            "mesh_results": mesh_rows,
            "finest_mesh_relative_error": mesh_rows[-1]["relative_error"],
        })
    return {
        "benchmark": "CANTILEVER_BEAM_COLUMN_COMPRESSION_SENSITIVITY",
        "cantilever_euler_critical_load_N": critical_load,
        "linear_tip_deflection_m": linear_deflection,
        "compression_sweep": rows,
        "engineering_status": "REVIEW REQUIRED",
        "note": (
            "Linearized beam-column tangent sensitivity against the exact "
            "prismatic cantilever solution. One-element results are not "
            "adequate near the critical load; mesh convergence is required. "
            "No nonlinear equilibrium iteration or design resistance check "
            "is performed."
        ),
    }

def column_end_restraint_buckling_benchmark(
    boundary_condition: str,
    elastic_modulus_pa: float = 200.0e9,
    second_moment_m4: float = 8.0e-5,
    length_m: float = 3.0,
    element_counts: tuple[int, ...] = (2, 4, 8, 16),
) -> dict:
    """Compare beam-column eigenloads with classical ideal-column end restraints.

    Supported restraints and analytical roots mu in P_cr = mu**2 E I / L**2:
    fixed-free (pi/2), pinned-pinned (pi), fixed-pinned (4.493409...),
    and fixed-fixed (2*pi). The fixed-pinned root is the first positive
    solution of tan(mu) = mu.

    This is a linear elastic eigenvalue benchmark, not a general frame
    stability or code-based buckling design solver.
    """
    roots = {
        "fixed-free": math.pi / 2.0,
        "pinned-pinned": math.pi,
        "fixed-pinned": 4.493409457909064,
        "fixed-fixed": 2.0 * math.pi,
    }
    if boundary_condition not in roots:
        raise ValueError(
            "boundary_condition must be one of: "
            + ", ".join(roots)
        )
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
    if boundary_condition == "fixed-fixed" and min(counts) < 2:
        raise ValueError("fixed-fixed benchmark requires at least two elements.")

    exact = roots[boundary_condition]**2 * E * I / length**2
    restraints = {
        "fixed-free": (0, 1),
        "pinned-pinned": (0, 2 * max(counts)),
        "fixed-pinned": (0, 1, 2 * max(counts)),
        "fixed-fixed": (0, 1, 2 * max(counts), 2 * max(counts) + 1),
    }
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
        fixed = set()
        if boundary_condition == "fixed-free":
            fixed.update((0, 1))
        elif boundary_condition == "pinned-pinned":
            fixed.update((0, 2*count))
        elif boundary_condition == "fixed-pinned":
            fixed.update((0, 1, 2*count))
        else:
            fixed.update((0, 1, 2*count, 2*count+1))
        free = np.array([i for i in range(ndof) if i not in fixed], dtype=int)
        kf = elastic[np.ix_(free, free)]
        gf = geometric_unit[np.ix_(free, free)]
        try:
            eigenvalues = np.linalg.eigvals(np.linalg.solve(gf, kf))
        except np.linalg.LinAlgError as exc:
            raise ValueError("Buckling benchmark geometric matrix is singular.") from exc
        candidates = [
            float(v.real) for v in eigenvalues
            if abs(float(v.imag)) <= 1e-8 * max(1.0, abs(float(v.real)))
            and math.isfinite(float(v.real)) and float(v.real) > 0.0
        ]
        if not candidates:
            raise ValueError("No positive real buckling eigenvalue was found.")
        critical = min(candidates)
        rows.append({
            "element_count": count,
            "critical_load_N": critical,
            "analytical_critical_load_N": exact,
            "relative_error": abs(critical - exact) / exact,
        })
    errors = [row["relative_error"] for row in rows]
    return {
        "benchmark": "CLASSICAL_COLUMN_END_RESTRAINT_EIGENVALUE",
        "boundary_condition": boundary_condition,
        "analytical_root_mu": roots[boundary_condition],
        "analytical_critical_load_N": exact,
        "mesh_results": rows,
        "error_reduces_with_refinement": all(
            later <= earlier for earlier, later in zip(errors, errors[1:])
        ),
        "finest_mesh_relative_error": errors[-1],
        "engineering_status": "REVIEW REQUIRED",
        "note": (
            "Ideal prismatic Euler-Bernoulli column eigenvalue benchmark only. "
            "No imperfections, residual stress, material nonlinearity, "
            "frame interaction, or design-code resistance checks."
        ),
    }


def column_slenderness_sweep(
    cases: list[dict],
    boundary_condition: str = "pinned-pinned",
    element_counts: tuple[int, ...] = (4, 8, 16),
) -> dict:
    """Evaluate ideal-column eigenvalue benchmarks across section/material cases.

    Each case must provide case_id, elastic_modulus_pa, area_m2,
    second_moment_m4, and length_m. The radius of gyration is sqrt(I/A);
    effective length factor K is pi/mu for the selected ideal restraint.
    The normalized Euler stress is checked against pi^2/(K L/r)^2.
    """
    roots = {
        "fixed-free": math.pi / 2.0,
        "pinned-pinned": math.pi,
        "fixed-pinned": 4.493409457909064,
        "fixed-fixed": 2.0 * math.pi,
    }
    if boundary_condition not in roots:
        raise ValueError("Unsupported column boundary_condition.")
    if not isinstance(cases, (list, tuple)) or not cases:
        raise ValueError("cases must be a nonempty list or tuple.")
    mu = roots[boundary_condition]
    effective_length_factor = math.pi / mu
    results = []
    seen_ids = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError("Every slenderness case must be a mapping.")
        case_id = case.get("case_id", f"case-{index + 1}")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen_ids:
            raise ValueError("case_id values must be unique nonempty strings.")
        seen_ids.add(case_id)
        try:
            E = float(case["elastic_modulus_pa"])
            area = float(case["area_m2"])
            inertia = float(case["second_moment_m4"])
            length = float(case["length_m"])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(
                "Each case requires finite E, area, I and length values."
            ) from exc
        if not all(math.isfinite(value) and value > 0.0
                   for value in (E, area, inertia, length)):
            raise ValueError("E, area, I and length must be finite and positive.")
        radius_gyration = math.sqrt(inertia / area)
        slenderness = effective_length_factor * length / radius_gyration
        benchmark = column_end_restraint_buckling_benchmark(
            boundary_condition=boundary_condition,
            elastic_modulus_pa=E,
            second_moment_m4=inertia,
            length_m=length,
            element_counts=element_counts,
        )
        exact_load = benchmark["analytical_critical_load_N"]
        exact_stress = exact_load / area
        normalized_stress = exact_stress / E
        euler_normalized_stress = math.pi**2 / slenderness**2
        results.append({
            "case_id": case_id,
            "material_label": str(case.get("material_label", "unspecified")),
            "section_label": str(case.get("section_label", "unspecified")),
            "area_m2": area,
            "second_moment_m4": inertia,
            "length_m": length,
            "radius_of_gyration_m": radius_gyration,
            "effective_length_factor": effective_length_factor,
            "slenderness_KL_over_r": slenderness,
            "analytical_critical_load_N": exact_load,
            "analytical_critical_stress_Pa": exact_stress,
            "normalized_critical_stress_over_E": normalized_stress,
            "euler_pi2_over_slenderness_squared": euler_normalized_stress,
            "normalized_stress_relative_error": abs(
                normalized_stress - euler_normalized_stress
            ) / euler_normalized_stress,
            "mesh_results": benchmark["mesh_results"],
            "finest_mesh_relative_error": benchmark["finest_mesh_relative_error"],
        })
    return {
        "benchmark": "IDEAL_COLUMN_SLENDERNESS_SWEEP",
        "boundary_condition": boundary_condition,
        "effective_length_factor": effective_length_factor,
        "cases": results,
        "nondimensional_scaling_valid": all(
            row["normalized_stress_relative_error"] <= 1e-12 for row in results
        ),
        "engineering_status": "REVIEW REQUIRED",
        "note": (
            "Elastic Euler slenderness verification only. It is not a code "
            "column curve, resistance factor, local-buckling check, or "
            "imperfection-sensitive design resistance."
        ),
    }

def frame_element_geometric_stiffness_3d(
    length_m: float,
    axial_force_N: float,
) -> np.ndarray:
    """Return the local 12x12 Euler-Bernoulli frame geometric stiffness.

    Local DOF order is [u, v, w, rx, ry, rz] at node i followed by
    [u, v, w, rx, ry, rz] at node j. Axial force is signed using the
    existing convention: tension positive, compression negative.

    The cubic-Hermite geometric kernel is assembled in the local-v/rz
    and local-w/ry bending planes. The latter plane uses the sign
    transformation required by the local elastic stiffness DOF convention.
    This is an element tangent contribution only, not a P-Delta solver.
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

    plane = beam_column_geometric_stiffness_2d(length, axial)
    result = np.zeros((12, 12), dtype=float)
    v_dofs = [1, 5, 7, 11]
    result[np.ix_(v_dofs, v_dofs)] += plane

    w_dofs = [2, 4, 8, 10]
    sign = np.diag([1.0, -1.0, 1.0, -1.0])
    result[np.ix_(w_dofs, w_dofs)] += sign @ plane @ sign
    return result

def transform_frame_geometric_stiffness_3d(
    local_stiffness: np.ndarray,
    rotation_local_from_global: np.ndarray,
) -> np.ndarray:
    """Transform a local 12x12 geometric matrix to global coordinates.

    The rotation convention matches fem_frame.element_transformation:
    rows of R are local unit axes expressed in global coordinates, hence
    d_local = T d_global and K_global = T.T K_local T.
    """
    matrix = np.asarray(local_stiffness, dtype=float)
    rotation = np.asarray(rotation_local_from_global, dtype=float)
    if matrix.shape != (12, 12) or not np.all(np.isfinite(matrix)):
        raise ValueError("local_stiffness must be a finite 12x12 matrix.")
    if rotation.shape != (3, 3) or not np.all(np.isfinite(rotation)):
        raise ValueError("rotation_local_from_global must be a finite 3x3 matrix.")
    if (not np.allclose(rotation @ rotation.T, np.eye(3), atol=1e-9)
            or np.linalg.det(rotation) < 0.999999):
        raise ValueError("Rotation must be right-handed and orthonormal.")
    transform = np.zeros((12, 12), dtype=float)
    for offset in (0, 3, 6, 9):
        transform[offset:offset+3, offset:offset+3] = rotation
    return transform.T @ matrix @ transform
