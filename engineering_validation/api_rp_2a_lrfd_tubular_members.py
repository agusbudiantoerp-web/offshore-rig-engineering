"""API RP 2A-LRFD 2nd Ed. (2019), reaffirmed 2024: Section 13.2 tubular axial checks.

Implemented scope is limited to undamaged circular tubulars, no hydrostatic pressure,
and the Section 13.2.3.3 local-buckling equation dimensional range noted in Annex A.
This module is an auditable engineering implementation, not a compliance certificate.
"""
from __future__ import annotations
import math
from typing import Any

API_REFERENCE = "API RP 2A-LRFD, 2nd Edition (August 2019), reaffirmed July 2024"
GAMMA_R_T = 1.05
GAMMA_R_C = 1.18
CX_IMPERFECTION_REDUCED = 0.3


def _positive(value: Any, name: str) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite and positive.") from exc
    if not math.isfinite(x) or x <= 0:
        raise ValueError(f"{name} must be finite and positive.")
    return x


def api_rp_2a_lrfd_tubular_axial_check(
    *, outer_diameter_m: float, wall_thickness_m: float, area_m2: float,
    iy_m4: float, iz_m4: float, yield_strength_pa: float,
    elastic_modulus_pa: float, axial_tension_n: float = 0.0,
    axial_compression_n: float = 0.0, unbraced_length_y_m: float | None = None,
    unbraced_length_z_m: float | None = None, effective_length_factor_y: float | None = None,
    effective_length_factor_z: float | None = None, hydrostatic_pressure_present: bool = False,
    member_id: str = "",
) -> dict:
    """Evaluate Section 13.2.2 tension and 13.2.3 compression/column/local buckling.

    Axial demands are nonnegative magnitudes in N from a factored FEM combination.
    Compression is blocked when hydrostatic pressure is present because the
    Section 13.2.3.2 equations cited here are expressly for its absence.
    """
    D = _positive(outer_diameter_m, "outer_diameter_m")
    t = _positive(wall_thickness_m, "wall_thickness_m")
    A = _positive(area_m2, "area_m2")
    Iy = _positive(iy_m4, "iy_m4")
    Iz = _positive(iz_m4, "iz_m4")
    Fy = _positive(yield_strength_pa, "yield_strength_pa")
    E = _positive(elastic_modulus_pa, "elastic_modulus_pa")
    Pt = float(axial_tension_n); Pc = float(axial_compression_n)
    if not all(math.isfinite(x) and x >= 0 for x in (Pt, Pc)):
        raise ValueError("Axial tension/compression demands must be finite nonnegative magnitudes.")
    if D <= 2*t:
        raise ValueError("Circular tubular requires D > 2t.")
    if Pc > 0 and (t < 0.006 or D/t > 120.0):
        raise NotImplementedError(
            "Section 13.2.3.3 Equation (13.2-10) implementation is limited to t >= 6 mm and D/t <= 120; "
            "refer to Annex A guidance for members outside this range. Tension-only yielding is not gated by this local-buckling limit."
        )

    tensile_stress = Pt / A
    tensile_capacity_stress = Fy / GAMMA_R_T
    tensile_utilization = tensile_stress / tensile_capacity_stress

    result = {
        "member_id": str(member_id), "api_reference": API_REFERENCE,
        "clause_references": ["13.2.2", "13.2.3.1", "13.2.3.2", "13.2.3.3"],
        "equation_references": ["13.2-1", "13.2-2", "13.2-3", "13.2-4",
                                "13.2-5", "13.2-6", "13.2-7", "13.2-8", "13.2-9", "13.2-10"],
        "input_basis": {"units": "SI", "section": "UNDAMAGED_CIRCULAR_TUBULAR",
                        "hydrostatic_pressure_present": bool(hydrostatic_pressure_present)},
        "tension": {
            "factored_axial_tension_N": Pt, "axial_tensile_stress_Pa": tensile_stress,
            "representative_tensile_strength_Pa": Fy, "gamma_R_t": GAMMA_R_T,
            "design_tensile_strength_Pa": tensile_capacity_stress,
            "utilization": tensile_utilization, "pass": tensile_utilization <= 1.0,
            "method": "GROSS_SECTION_YIELDING",
        },
        "engineering_status": "REVIEW REQUIRED",
        "api_compliance_status": "PARTIAL_IMPLEMENTATION_NOT_APPROVAL",
    }

    if Pc > 0 and hydrostatic_pressure_present:
        raise NotImplementedError(
            "Section 13.2.3.2 column buckling equations used here apply in the absence of hydrostatic pressure."
        )
    if Pc > 0:
        required = {
            "unbraced_length_y_m": unbraced_length_y_m,
            "unbraced_length_z_m": unbraced_length_z_m,
            "effective_length_factor_y": effective_length_factor_y,
            "effective_length_factor_z": effective_length_factor_z,
        }
        missing = [k for k, v in required.items() if v is None]
        if missing:
            raise ValueError("Compression check requires explicit " + ", ".join(missing) + ".")
        Ly = _positive(unbraced_length_y_m, "unbraced_length_y_m")
        Lz = _positive(unbraced_length_z_m, "unbraced_length_z_m")
        Ky = _positive(effective_length_factor_y, "effective_length_factor_y")
        Kz = _positive(effective_length_factor_z, "effective_length_factor_z")
        ry = math.sqrt(Iy / A); rz = math.sqrt(Iz / A)
        slender_y = Ky * Ly / ry
        slender_z = Kz * Lz / rz
        fe_y = math.pi**2 * E / slender_y**2
        fe_z = math.pi**2 * E / slender_z**2
        fe = min(fe_y, fe_z)
        fxe = 2.0 * CX_IMPERFECTION_REDUCED * E * t / D
        fy_over_fxe = Fy / fxe
        fyc = Fy if fy_over_fxe <= 0.170 else (1.047 - 0.274 * fy_over_fxe) * Fy
        if not math.isfinite(fyc) or fyc <= 0:
            raise ValueError("Local-buckling strength is nonpositive; this geometry/material is outside the supported equation range.")
        slenderness_parameter = math.sqrt(fyc / fe)
        if slenderness_parameter <= 1.34:
            fc = (1.0 - 0.278 * slenderness_parameter**2) * fyc
            column_branch = "EQUATION_13.2-5"
        else:
            fc = 0.9 / slenderness_parameter**2 * fyc
            column_branch = "EQUATION_13.2-6"
        compression_stress = Pc / A
        design_compression_stress = fc / GAMMA_R_C
        compression_utilization = compression_stress / design_compression_stress
        result["compression"] = {
            "factored_axial_compression_N": Pc, "axial_compressive_stress_Pa": compression_stress,
            "effective_length_y_m": Ky * Ly, "effective_length_z_m": Kz * Lz,
            "radius_of_gyration_y_m": ry, "radius_of_gyration_z_m": rz,
            "slenderness_KL_over_r_y": slender_y, "slenderness_KL_over_r_z": slender_z,
            "Euler_stress_y_Pa": fe_y, "Euler_stress_z_Pa": fe_z,
            "governing_Euler_stress_Pa": fe, "Cx": CX_IMPERFECTION_REDUCED,
            "elastic_local_buckling_stress_fxe_Pa": fxe, "Fy_over_fxe": fy_over_fxe,
            "representative_local_buckling_strength_fyc_Pa": fyc,
            "column_slenderness_parameter_lambda": slenderness_parameter,
            "column_buckling_branch": column_branch,
            "representative_compressive_strength_fc_Pa": fc,
            "gamma_R_c": GAMMA_R_C, "design_compressive_strength_Pa": design_compression_stress,
            "utilization": compression_utilization, "pass": compression_utilization <= 1.0,
            "method": "API_13.2_LOCAL_BUCKLING_PLUS_COLUMN_BUCKLING",
        }
    else:
        result["compression"] = {
            "status": "NOT_EVALUATED_ZERO_COMPRESSION_DEMAND",
            "method": "NO_COMPRESSION_DEMAND",
        }
    result["overall_pass"] = bool(result["tension"]["pass"] and
        result["compression"].get("pass", True))
    return result


def axial_demands_from_fem_end_actions(end_actions_local_n_nm: list[float]) -> dict:
    """Recover conservative end axial demand magnitudes from a 12-component local end-force vector.

    The FEM convention is [end-i six DOFs, end-j six DOFs]. The internal axial
    force is -Fxi at end i and +Fxj at end j; both end sections are enveloped.
    """
    import numpy as np
    values = np.asarray(end_actions_local_n_nm, dtype=float)
    if values.shape != (12,) or not np.all(np.isfinite(values)):
        raise ValueError("FEM end actions must contain 12 finite local N/Nm components.")
    end_i_tension = -float(values[0]); end_j_tension = float(values[6])
    tension = max(0.0, end_i_tension, end_j_tension)
    compression = max(0.0, -end_i_tension, -end_j_tension)
    return {"axial_tension_N": tension, "axial_compression_N": compression,
            "end_i_internal_axial_N": end_i_tension, "end_j_internal_axial_N": end_j_tension,
            "method": "END_SECTION_INTERNAL_AXIAL_ENVELOPE"}
