"""Preliminary bolted and welded connection screening calculations.

This module deliberately avoids claiming code compliance. It uses transparent
nominal mechanics checks for early sizing only; project code factors, load
combinations, block shear, prying, fatigue, weld-group elastic distribution,
local buckling and detailed joint behaviour are outside this screening model.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math


@dataclass(frozen=True)
class ConnectionLoads:
    axial_tension_N: float
    shear_N: float
    moment_Nm: float
    lever_arm_m: float


@dataclass(frozen=True)
class BoltedConnection:
    bolt_count: int
    bolt_diameter_mm: float
    bolt_fu_mpa: float
    shear_planes: int
    plate_thickness_mm: float
    plate_fu_mpa: float
    edge_distance_mm: float
    pitch_mm: float
    bolt_rows: int | None = None
    bolt_columns: int | None = None


@dataclass(frozen=True)
class WeldedConnection:
    weld_leg_mm: float
    effective_length_mm: float
    electrode_fu_mpa: float
    plate_thickness_mm: float
    plate_fu_mpa: float


def _finite_positive(values: dict, allow_zero: tuple[str, ...] = ()) -> None:
    for name, value in values.items():
        try:
            valid = math.isfinite(float(value))
        except (TypeError, ValueError, OverflowError):
            valid = False
        if not valid:
            raise ValueError(f"{name} must be a finite number.")
        if name not in allow_zero and float(value) <= 0:
            raise ValueError(f"{name} must be greater than zero.")
        if name in allow_zero and float(value) < 0:
            raise ValueError(f"{name} cannot be negative.")


def _load_demands(loads: ConnectionLoads) -> dict:
    values = asdict(loads)
    _finite_positive(values, allow_zero=("axial_tension_N", "shear_N", "moment_Nm"))
    if loads.lever_arm_m <= 0:
        raise ValueError("lever_arm_m must be greater than zero.")
    # Screening idealisation: resolve the applied moment into an equivalent
    # axial couple force using the user-defined connection lever arm.
    moment_equivalent_N = loads.moment_Nm / loads.lever_arm_m
    tension_total_N = max(0.0, loads.axial_tension_N) + moment_equivalent_N
    return {
        "axial_tension_demand_N": max(0.0, tension_total_N),
        "shear_demand_N": loads.shear_N,
        "moment_equivalent_force_N": moment_equivalent_N,
        "resultant_demand_N": math.hypot(max(0.0, tension_total_N), loads.shear_N),
    }


def calculate_bolted_connection(loads: ConnectionLoads, data: BoltedConnection) -> dict:
    """Calculate preliminary bolt shear/tension and plate bearing screening ratios."""
    _finite_positive({k: v for k, v in asdict(data).items() if v is not None})
    if data.bolt_count < 1 or int(data.bolt_count) != data.bolt_count:
        raise ValueError("bolt_count must be a positive integer.")
    if data.shear_planes < 1 or int(data.shear_planes) != data.shear_planes:
        raise ValueError("shear_planes must be a positive integer.")
    d = data.bolt_diameter_mm
    lc = min(data.edge_distance_mm - d / 2.0, data.pitch_mm - d)
    if lc <= 0:
        raise ValueError("Edge distance and pitch must provide positive bolt clear distance.")
    area_mm2 = math.pi * d**2 / 4.0
    bolt_shear_capacity_N = data.bolt_count * data.shear_planes * 0.6 * data.bolt_fu_mpa * area_mm2
    bolt_tension_capacity_N = data.bolt_count * 0.75 * data.bolt_fu_mpa * area_mm2
    bearing_per_bolt_N = min(
        1.2 * lc * data.plate_thickness_mm * data.plate_fu_mpa,
        2.4 * d * data.plate_thickness_mm * data.plate_fu_mpa,
    )
    bearing_capacity_N = data.bolt_count * bearing_per_bolt_N
    demand = _load_demands(loads)
    moment_method = "user_defined_lever_arm_equivalent_force"
    if data.bolt_rows is not None or data.bolt_columns is not None:
        if data.bolt_rows is None or data.bolt_columns is None:
            raise ValueError("Specify both bolt_rows and bolt_columns, or leave both unset.")
        if int(data.bolt_rows) != data.bolt_rows or int(data.bolt_columns) != data.bolt_columns:
            raise ValueError("Bolt rows and columns must be integers.")
        if data.bolt_rows < 1 or data.bolt_columns < 1 or data.bolt_rows * data.bolt_columns != data.bolt_count:
            raise ValueError("Bolt rows × columns must equal the total bolt count.")
        if data.bolt_rows > 1:
            row_y = [
                (row - (data.bolt_rows - 1) / 2.0) * data.pitch_mm
                for row in range(data.bolt_rows)
            ]
            sum_y_squared = data.bolt_columns * sum(y * y for y in row_y)
            if sum_y_squared <= 0:
                raise ValueError("Bolt group geometry cannot resist the entered moment about this axis.")
            axial_per_bolt = loads.axial_tension_N / data.bolt_count
            moment_per_bolt = [
                loads.moment_Nm * 1000.0 * y / sum_y_squared
                for y in row_y
                for _ in range(data.bolt_columns)
            ]
            bolt_tension_forces = [max(0.0, axial_per_bolt + m) for m in moment_per_bolt]
            max_bolt_tension_N = max(bolt_tension_forces)
            moment_method = "elastic_bolt_group_tension_distribution_about_horizontal_axis"
            demand["axial_tension_demand_N"] = loads.axial_tension_N
            demand["max_bolt_tension_demand_N"] = max_bolt_tension_N
            demand["average_direct_shear_per_bolt_N"] = loads.shear_N / data.bolt_count
            demand["moment_distribution_method"] = moment_method
        else:
            max_bolt_tension_N = demand["axial_tension_demand_N"] / data.bolt_count
            demand["max_bolt_tension_demand_N"] = max_bolt_tension_N
            demand["average_direct_shear_per_bolt_N"] = loads.shear_N / data.bolt_count
            demand["moment_distribution_method"] = "single_row_lever_arm_fallback"
    else:
        max_bolt_tension_N = demand["axial_tension_demand_N"] / data.bolt_count
        demand["max_bolt_tension_demand_N"] = max_bolt_tension_N
        demand["average_direct_shear_per_bolt_N"] = loads.shear_N / data.bolt_count
        demand["moment_distribution_method"] = moment_method
    max_bolt_shear_N = loads.shear_N / data.bolt_count
    shear_ratio = max_bolt_shear_N / (bolt_shear_capacity_N / data.bolt_count) if bolt_shear_capacity_N else math.inf
    tension_ratio = max_bolt_tension_N / (bolt_tension_capacity_N / data.bolt_count) if bolt_tension_capacity_N else math.inf
    bearing_ratio = max_bolt_shear_N / (bearing_capacity_N / data.bolt_count) if bearing_capacity_N else math.inf
    interaction = math.hypot(shear_ratio, tension_ratio)
    ratios = {
        "bolt_shear_ratio": shear_ratio,
        "bolt_tension_ratio": tension_ratio,
        "plate_bearing_ratio": bearing_ratio,
        "screening_interaction_ratio": interaction,
    }
    return {
        "connection_type": "BOLTED",
        "units": {"force": "N", "moment": "N.m", "stress": "MPa", "dimensions": "mm"},
        "inputs": {"loads": asdict(loads), "connection": asdict(data)},
        "demands": demand,
        "nominal_screening_resistances": {
            "bolt_group_shear_N": bolt_shear_capacity_N,
            "bolt_group_tension_N": bolt_tension_capacity_N,
            "plate_bearing_N": bearing_capacity_N,
            "clear_distance_mm": lc,
            "single_bolt_area_mm2": area_mm2,
        },
        "utilization_ratios": ratios,
        "screening_result": "WITHIN_SCREENING_LIMITS" if max(ratios.values()) <= 1.0 else "EXCEEDS_SCREENING_LIMITS",
        "status": "REVIEW REQUIRED",
        "calculation_basis": (
            "Nominal screening: bolt shear=0.6FuAb per shear plane; bolt tension=0.75FuAb; "
            "plate bearing=min(1.2Lc t Fu, 2.4d t Fu) per bolt. Applied moment is converted "
            "to an equivalent force using the entered lever arm. No resistance factors or "
            "code load combinations are applied."
        ),
        "limitations": [
            "Not a code-compliant design check and not approval for fabrication or offshore use.",
            "Excludes bolt slip, pretension, combined tension-shear code equations, prying, block shear, tear-out, net-section rupture, fatigue, corrosion and installation tolerances.",
            "Assumes equal load sharing across bolts and the specified number of shear planes.",
            "The default/one-row moment-to-force lever-arm method is a user-defined preliminary approximation; multi-row bolt tension uses elastic axial distribution about one axis only.",
            "Bolt group shear includes direct shear only; torsional shear distribution and biaxial bending are not implemented.",
        ],
    }


def calculate_welded_connection(loads: ConnectionLoads, data: WeldedConnection) -> dict:
    """Calculate preliminary fillet-weld throat resistance under resultant force."""
    _finite_positive(asdict(data))
    if data.weld_leg_mm > data.plate_thickness_mm:
        raise ValueError("Weld leg size cannot exceed the entered connected plate thickness in this screening tool.")
    throat_mm = 0.707 * data.weld_leg_mm
    throat_area_mm2 = throat_mm * data.effective_length_mm
    nominal_capacity_N = 0.6 * data.electrode_fu_mpa * throat_area_mm2
    base_metal_area_mm2 = data.plate_thickness_mm * data.effective_length_mm
    base_metal_capacity_N = 0.6 * data.plate_fu_mpa * base_metal_area_mm2
    demand = _load_demands(loads)
    resultant = demand["resultant_demand_N"]
    ratio = resultant / nominal_capacity_N if nominal_capacity_N else math.inf
    base_metal_ratio = resultant / base_metal_capacity_N if base_metal_capacity_N else math.inf
    return {
        "connection_type": "WELDED_FIXED",
        "weld_type": "FILLET_WELD",
        "units": {"force": "N", "moment": "N.m", "stress": "MPa", "dimensions": "mm"},
        "inputs": {"loads": asdict(loads), "connection": asdict(data)},
        "demands": demand,
        "nominal_screening_resistances": {
            "effective_throat_mm": throat_mm,
            "effective_throat_area_mm2": throat_area_mm2,
            "weld_group_nominal_shear_N": nominal_capacity_N,
            "connected_plate_nominal_shear_screening_N": base_metal_capacity_N,
            "connected_plate_effective_area_mm2": base_metal_area_mm2,
        },
        "utilization_ratios": {
            "weld_resultant_screening_ratio": ratio,
            "connected_plate_shear_screening_ratio": base_metal_ratio,
        },
        "screening_result": "WITHIN_SCREENING_LIMITS" if max(ratio, base_metal_ratio) <= 1.0 else "EXCEEDS_SCREENING_LIMITS",
        "status": "REVIEW REQUIRED",
        "calculation_basis": (
            "Fillet throat=0.707 x leg; nominal weld screening resistance=0.6FEXX x effective "
            "throat area. Axial and shear demand are combined as a resultant; moment is converted "
            "to an equivalent force using the entered lever arm. No code resistance factors or "
            "weld-group stress distribution are applied."
        ),
        "limitations": [
            "Not a code-compliant design check and not approval for fabrication or offshore use.",
            "Excludes weld-group elastic stress distribution, directional strength increase, base-metal limit states, HAZ, lamellar tearing, fatigue, residual stress, distortion, inspection class and workmanship.",
            "Assumes a uniform effective fillet weld along the entered effective length.",
            "The moment-to-force lever-arm idealisation is preliminary and must be replaced by a weld-group analysis for design.",
        ],
    }
