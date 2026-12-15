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



def classical_damping_matrix(
    mass: np.ndarray, modes: np.ndarray, natural_frequencies: np.ndarray,
    damping_ratios: np.ndarray,
) -> np.ndarray:
    """Build physical C for classical modal damping with mass-normalized modes.

    Assumes a complete square modal basis and Phi.T M Phi = I. Then
    C = M Phi diag(2*zeta_i*omega_i) Phi.T M, giving
    Phi.T C Phi = diag(2*zeta_i*omega_i).
    This is an explicit proportional/classical damping construction, not a
    claim that the platform's real damping is classically proportional.
    """
    m = np.asarray(mass, dtype=float)
    phi = np.asarray(modes, dtype=float)
    wn = np.asarray(natural_frequencies, dtype=float)
    zeta = np.asarray(damping_ratios, dtype=float)
    if m.ndim != 2 or m.shape[0] != m.shape[1]:
        raise ValueError("mass must be square.")
    n = m.shape[0]
    if phi.shape != (n, n) or wn.shape != (n,) or zeta.shape != (n,):
        raise ValueError("a complete square mode basis and matching modal arrays are required.")
    if not all(np.isfinite(a).all() for a in (m, phi, wn, zeta)):
        raise ValueError("modal damping inputs must be finite.")
    if not np.allclose(m, m.T, rtol=1e-10, atol=1e-12):
        raise ValueError("mass must be symmetric.")
    if np.any(wn <= 0) or np.any(zeta < 0):
        raise ValueError("natural frequencies must be positive and damping ratios nonnegative.")
    gram = phi.T @ m @ phi
    if not np.allclose(gram, np.eye(n), rtol=1e-8, atol=1e-10):
        raise ValueError("modes must be mass-normalized and mutually orthogonal.")
    modal_c = np.diag(2.0 * zeta * wn)
    c = m @ phi @ modal_c @ phi.T @ m
    return 0.5 * (c + c.T)


def modal_damping_projection(
    modes: np.ndarray, damping: np.ndarray
) -> np.ndarray:
    """Return Phi.T C Phi after validating compatible finite matrices."""
    phi = np.asarray(modes, dtype=float)
    c = np.asarray(damping, dtype=float)
    if phi.ndim != 2 or c.shape != (phi.shape[0], phi.shape[0]):
        raise ValueError("damping must be square and match physical DOFs.")
    if not np.isfinite(phi).all() or not np.isfinite(c).all():
        raise ValueError("modal damping inputs must be finite.")
    if not np.allclose(c, c.T, rtol=1e-10, atol=1e-12):
        raise ValueError("physical damping matrix must be symmetric.")
    return phi.T @ c @ phi
