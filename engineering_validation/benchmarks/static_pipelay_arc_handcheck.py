"""Independent frictionless circular-roller arc equilibrium hand-check.

Integrates the tangential component of a uniform vertical line load over a
circular arc. This checks only the zero-friction limiting case; it does not
validate the finite-friction recurrence or its denominator.
"""
from __future__ import annotations

import math


def frictionless_arc_tension_by_quadrature(
    upstream_tension_n: float,
    radius_m: float,
    line_weight_n_m: float,
    angle_start_deg: float,
    angle_end_deg: float,
    *,
    quadrature_order: int = 64,
) -> float:
    values = (upstream_tension_n, radius_m, line_weight_n_m,
              angle_start_deg, angle_end_deg)
    if not all(math.isfinite(float(v)) for v in values):
        raise ValueError("Arc equilibrium inputs must be finite.")
    if upstream_tension_n < 0 or radius_m <= 0 or line_weight_n_m < 0:
        raise ValueError("Tension/weight must be non-negative and radius positive.")
    if quadrature_order < 2:
        raise ValueError("Quadrature order must be at least two.")

    # Gauss-Legendre integration of dT/d(phi) = -R*w*sin(phi),
    # with phi in radians. The sign convention matches the source's
    # frictionless limit for the stated upstream/downstream angle order.
    nodes, weights = _gauss_legendre_nodes_weights(quadrature_order)
    a = math.radians(angle_start_deg)
    b = math.radians(angle_end_deg)
    midpoint = 0.5 * (a + b)
    half_width = 0.5 * (b - a)
    integral = 0.0
    for node, weight in zip(nodes, weights):
        phi = midpoint + half_width * node
        integral += weight * (-radius_m * line_weight_n_m * math.sin(phi))
    return upstream_tension_n + half_width * integral


def _gauss_legendre_nodes_weights(order: int) -> tuple[list[float], list[float]]:
    # Newton iteration on Legendre roots, independent of the solver recurrence.
    nodes = [0.0] * order
    weights = [0.0] * order
    for i in range((order + 1) // 2):
        z = math.cos(math.pi * (i + 0.75) / (order + 0.5))
        for _ in range(100):
            p1, p2 = 1.0, 0.0
            for j in range(1, order + 1):
                p3 = p2
                p2 = p1
                p1 = ((2*j - 1)*z*p2 - (j - 1)*p3) / j
            derivative = order * (z*p1 - p2) / (z*z - 1.0)
            next_z = z - p1 / derivative
            if abs(next_z - z) < 1e-15:
                z = next_z
                break
            z = next_z
        p1, p2 = 1.0, 0.0
        for j in range(1, order + 1):
            p3 = p2
            p2 = p1
            p1 = ((2*j - 1)*z*p2 - (j - 1)*p3) / j
        derivative = order * (z*p1 - p2) / (z*z - 1.0)
        weight = 2.0 / ((1.0 - z*z) * derivative*derivative)
        nodes[i], nodes[order - 1 - i] = -z, z
        weights[i] = weights[order - 1 - i] = weight
    return nodes, weights
