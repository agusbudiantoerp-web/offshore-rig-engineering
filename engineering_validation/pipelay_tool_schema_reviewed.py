"""Reviewed numeric schema for the Quacking Dolphin static-pipelay tool.

This schema is isolated and is not wired into the production chat tool. It keeps
fractional geometry/material inputs representable and rejects non-finite values.
Cross-field and geometric checks are delegated to the existing solver guardrail.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .pipelay_guardrails import (
    StaticPipelayInputs,
    ValidationError,
    validate_static_pipelay_inputs,
)


class StaticPipelayToolInputReviewed(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    ODs: float = Field(gt=0, description="Steel pipe outside diameter [mm]")
    ts: float = Field(gt=0, description="Steel pipe wall thickness [mm]")
    Es: float = Field(gt=0, description="Young's modulus [GPa]")
    SMYS: float = Field(gt=0, description="Specified minimum yield strength [MPa]")
    rho_s: float = Field(gt=0, description="Steel density [kg/m3]")
    tFBE: float = Field(ge=0, description="FBE thickness [mm]")
    rhoFBE: float = Field(ge=0, description="FBE density [kg/m3]")
    tconc: float = Field(ge=0, description="Concrete coating thickness [mm]")
    rho_conc: float = Field(ge=0, description="Concrete density [kg/m3]")
    d: float = Field(gt=0, description="Water depth [m]")
    rho_sea: float = Field(gt=0, description="Seawater density [kg/m3]")
    mu_roller: float = Field(ge=0, description="Roller friction coefficient [-]")
    thetaPT: float = Field(description="Firing-line inclination [deg]")
    LFL: float = Field(gt=0, description="Firing-line length [m]")
    RB: float = Field(gt=0, description="Over-bend radius [m]")
    ELPT: float = Field(description="Tangent-point elevation [m]")
    LPT: float = Field(description="Tangent/reference horizontal distance [m]")
    ELWL: float = Field(description="Water-level elevation [m]")
    LMP: float = Field(description="Reference/marriage-point horizontal distance [m]")
    RS: float = Field(gt=0, description="Stinger radius [m]")
    CL: float = Field(gt=0, description="Stinger chord length [m]")

    def to_validated_solver_inputs(self) -> StaticPipelayInputs:
        data = StaticPipelayInputs(**self.model_dump())
        issues = validate_static_pipelay_inputs(data)
        if issues:
            raise ValidationError("Static pipelay tool input rejected: " + " ".join(issues))
        return data
