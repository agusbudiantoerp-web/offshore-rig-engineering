"""Conditioning diagnostic for the inherited static-pipelay roller denominator.

This reports the algebraic denominator and reciprocal amplification only.
It does not validate the friction law, contact mechanics, or sign convention.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class RollerDenominatorDiagnostic:
    angle_difference_deg: float
    friction_coefficient: float
    denominator: float
    reciprocal_amplification: float


def diagnose_roller_denominator(
    phi1_deg: float,
    phi2_deg: float,
    friction_coefficient: float,
) -> RollerDenominatorDiagnostic:
    """Evaluate D=1-mu*sin((phi1-phi2)/2) and report 1/D.

    Angles are in degrees, matching the legacy solver interface. A
    non-positive denominator is rejected because the legacy recurrence
    becomes singular or changes sign there. Positive but small denominators
    are reported without an arbitrary pass/fail threshold.
    """
    values = (phi1_deg, phi2_deg, friction_coefficient)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("Roller angles and friction coefficient must be finite.")
    mu = float(friction_coefficient)
    if mu < 0.0:
        raise ValueError("Friction coefficient cannot be negative.")

    delta = float(phi1_deg) - float(phi2_deg)
    denominator = 1.0 - mu * math.sin(math.radians(delta / 2.0))
    if not math.isfinite(denominator) or denominator <= 0.0:
        raise ValueError("Roller recurrence denominator must be finite and positive.")

    amplification = 1.0 / denominator
    if not math.isfinite(amplification):
        raise ValueError("Roller recurrence reciprocal amplification is not finite.")

    return RollerDenominatorDiagnostic(
        angle_difference_deg=delta,
        friction_coefficient=mu,
        denominator=denominator,
        reciprocal_amplification=amplification,
    )
