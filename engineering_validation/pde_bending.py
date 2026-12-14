"""Post-processing helpers for PDE pipe bending response."""
from __future__ import annotations

import numpy as np


def bending_moment_resultant(bending_components) -> float:
    """Return the Euclidean resultant of the two orthogonal bending moments.

    The torsional component must be excluded by the caller. For an isotropic
    circular section, the maximum elastic bending strain uses the resultant
    bending moment, not the largest signed component.
    """
    values = np.asarray(bending_components, dtype=float)
    if values.shape != (2,):
        raise ValueError("exactly two orthogonal bending components are required")
    if not np.isfinite(values).all():
        raise ValueError("bending components must be finite")
    return float(np.linalg.norm(values))
