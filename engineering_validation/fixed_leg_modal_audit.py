"""Independent modal-algebra references for the fixed-leg review."""
from __future__ import annotations

import numpy as np


def mass_normalize_modes(mass: np.ndarray, modes: np.ndarray) -> np.ndarray:
    """Normalize each eigenvector column so Phi.T @ M @ Phi has unit diagonal."""
    m = np.asarray(mass, dtype=float)
    phi = np.asarray(modes, dtype=float)
    if m.ndim != 2 or m.shape[0] != m.shape[1]:
        raise ValueError("mass must be square.")
    if phi.ndim != 2 or phi.shape[0] != m.shape[0]:
        raise ValueError("modes must have one row per physical DOF.")
    if not np.isfinite(m).all() or not np.isfinite(phi).all():
        raise ValueError("mass and modes must be finite.")
    if not np.allclose(m, m.T, rtol=1e-10, atol=1e-12):
        raise ValueError("mass must be symmetric.")
    gram = phi.T @ m @ phi
    norms = np.diag(gram)
    if np.any(norms <= 0) or not np.isfinite(norms).all():
        raise ValueError("each mode must have positive finite generalized mass.")
    return phi / np.sqrt(norms)[None, :]


def project_generalized_force(modes: np.ndarray, force: np.ndarray) -> np.ndarray:
    """Project one physical generalized-force vector into all modes: Phi.T @ F."""
    phi = np.asarray(modes, dtype=float)
    f = np.asarray(force, dtype=float)
    if phi.ndim != 2 or f.shape != (phi.shape[0],):
        raise ValueError("force must match the physical DOF count.")
    if not np.isfinite(phi).all() or not np.isfinite(f).all():
        raise ValueError("modes and force must be finite.")
    return phi.T @ f


def reconstruct_physical_response(modes: np.ndarray, modal_response: np.ndarray) -> np.ndarray:
    """Reconstruct physical DOF response: q_physical = Phi @ q_modal."""
    phi = np.asarray(modes, dtype=float)
    q_modal = np.asarray(modal_response, dtype=float)
    if phi.ndim != 2 or q_modal.shape != (phi.shape[1],):
        raise ValueError("modal response must match the mode count.")
    if not np.isfinite(phi).all() or not np.isfinite(q_modal).all():
        raise ValueError("modes and modal response must be finite.")
    return phi @ q_modal
