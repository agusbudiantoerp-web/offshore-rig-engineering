"""Algebraic diagnostics for 6-DOF vessel matrices in the reviewed PDE notebook.

The diagnostic checks matrix structure only. It does not establish that the
coefficients, reference point, or physical model are correct.
"""
from __future__ import annotations

import numpy as np


def symmetric_matrix_diagnostic(matrix, *, symmetry_rtol: float = 1e-10,
                                eigenvalue_rtol: float = 1e-10) -> dict:
    """Report symmetry and definiteness using the symmetric part's spectrum."""
    value = np.asarray(matrix, dtype=float)
    if value.ndim != 2 or value.shape[0] != value.shape[1] or value.shape[0] == 0:
        raise ValueError("matrix must be a non-empty square array")
    if not np.isfinite(value).all():
        raise ValueError("matrix must contain only finite values")
    scale = max(float(np.linalg.norm(value, ord="fro")), 1.0)
    symmetry_defect = float(np.linalg.norm(value - value.T, ord="fro") / scale)
    symmetric_part = 0.5 * (value + value.T)
    eigenvalues = np.linalg.eigvalsh(symmetric_part)
    spectral_scale = max(float(np.max(np.abs(eigenvalues))), 1.0)
    tolerance = eigenvalue_rtol * spectral_scale
    return {
        "symmetry_relative_defect": symmetry_defect,
        "eigenvalues_symmetric_part": eigenvalues.tolist(),
        "minimum_eigenvalue": float(eigenvalues[0]),
        "symmetry_within_tolerance": symmetry_defect <= symmetry_rtol,
        "positive_definite": bool(eigenvalues[0] > tolerance),
        "positive_semidefinite": bool(eigenvalues[0] >= -tolerance),
        "numerical_zero_eigenvalue_count": int(np.count_nonzero(np.abs(eigenvalues) <= tolerance)),
    }
