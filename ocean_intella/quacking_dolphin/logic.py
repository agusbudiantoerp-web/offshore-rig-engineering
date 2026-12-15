"""Groq-backed LLM configuration and validated static pipelay tool."""
import os
from pathlib import Path
import json
import sys

import langchain_openai
from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field

# Keep local config.py support while making Groq the sole configured provider.
try:
    from config import GROQ_API_KEY
except ImportError:
    GROQ_API_KEY = None

if not GROQ_API_KEY:
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
if not GROQ_API_KEY:
    try:
        import streamlit as st
        GROQ_API_KEY = st.secrets.get("GROQ_API_KEY")
    except Exception:
        GROQ_API_KEY = None

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from engineering_validation.pipelay_guardrails import (
    StaticPipelayInputs,
    validate_static_pipelay_inputs,
)
from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay


GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# GPT-OSS 120B is listed by Groq as a production model with tool-use support.
GROQ_MODEL = "openai/gpt-oss-120b"


class DialogModel:
    openai_client = None
    _model = None

    def __init__(self, model, api_key_):
        self._model = model
        self._key = api_key_
        self.openai_client = langchain_openai.ChatOpenAI(
            model=self._model,
            api_key=self._key,
            base_url=GROQ_BASE_URL,
        )


class StaticAnInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    # Pipe data
    ODs: float = Field(..., description="Outer diameter of steel pipe, [mm]")
    ts: float = Field(..., description="Wall thickness of steel pipe, [mm]")
    Es: float = Field(..., description="Young's modulus of steel, [GPa]")
    SMYS: float = Field(..., description="SMYS for X52 steel, [MPa]")
    rho_s: float = Field(..., description="Density of steel,[kg⋅m^−3]")
    tFBE: float = Field(..., description="Thickness of FBE insulation layer, [mm]")
    rhoFBE: float = Field(..., description="Density of FBE, [kg⋅m^−3]")
    tconc: float = Field(..., description="Thickness of concrete coating,[mm]")
    rho_conc: float = Field(..., description="Density of concrete,[kg⋅m^−3]")

    # Environmental data
    d: float = Field(..., description="Water depth, [m]")
    rho_sea: float = Field(..., description="Density of seawater,[kg⋅m^−3]")

    # Pipe Launch Rollers
    mu_roller: float = Field(..., description="Roller friction for pipe on stinger.")

    # Lay-Barge Input Data
    thetaPT: float = Field(..., description="Angle of inclination of firing line from horizontal, [deg]")
    LFL: float = Field(..., description="Length of pipe on inclined firing line, [m]")
    RB: float = Field(..., description="Radius of over-bend curve between stinger and straight section of firing line, [m]")
    ELPT: float = Field(..., description="Height of Point of Tangent above Reference Point (sternpost at keel level), [m]")
    LPT: float = Field(..., description="Horizontal distance between Point of Tangent and Reference Point, [m]")
    ELWL: float = Field(..., description="Elevation of Water Level above Reference Point, [m]")
    LMP: float = Field(..., description="Horizontal distance between Reference Point and Marriage Point, [m]")
    RS: float = Field(..., description="Stinger radius, [m]")
    CL: float = Field(..., description="Chord length of the stinger between the Marriage Point and the Lift-Off Point at the second from last roller, [m]")


def _build_inputs(values):
    return StaticPipelayInputs(**values)


@tool(args_schema=StaticAnInput)
def preflight_static_pipelay_inputs(
    ODs, ts, Es, SMYS, rho_s, tFBE, rhoFBE, tconc, rho_conc, d,
    rho_sea, mu_roller, thetaPT, LFL, RB, ELPT, LPT, ELWL, LMP, RS, CL,
):
    """Validate all 21 static-pipelay inputs and derived geometry before solver execution.

    Dimensions: pipe/coating diameters and thicknesses in mm; elastic modulus
    in GPa; SMYS in MPa; densities in kg/m3; water depth and vessel/stinger
    geometry in m; angles in degrees; roller friction coefficient dimensionless.
    """
    data = _build_inputs({
        "ODs": ODs, "ts": ts, "Es": Es, "SMYS": SMYS, "rho_s": rho_s,
        "tFBE": tFBE, "rhoFBE": rhoFBE, "tconc": tconc, "rho_conc": rho_conc,
        "d": d, "rho_sea": rho_sea, "mu_roller": mu_roller,
        "thetaPT": thetaPT, "LFL": LFL, "RB": RB, "ELPT": ELPT,
        "LPT": LPT, "ELWL": ELWL, "LMP": LMP, "RS": RS, "CL": CL,
    })
    issues = validate_static_pipelay_inputs(data)
    if issues:
        return json.dumps({
            "preflight": "REJECTED",
            "issues": issues,
            "solver_executed": False,
        }, ensure_ascii=False)
    return json.dumps({
        "preflight": "INPUT_CHECKS_PASSED_ONLY",
        "checked_parameter_count": 21,
        "solver_executed": False,
        "notice": "Pre-flight checks do not validate the inherited engineering model or establish code compliance.",
    }, ensure_ascii=False)


@tool(args_schema=StaticAnInput)
def get_static_pipelay_res(ODs, ts, Es, SMYS, rho_s, tFBE, rhoFBE, tconc, rho_conc, d,
                            rho_sea, mu_roller, thetaPT, LFL, RB, ELPT, LPT, ELWL, LMP, RS, CL):
    """Preliminary static pipelay analysis; friction travel-direction applicability is unverified."""
    preflight_inputs = _build_inputs({
        "ODs": ODs, "ts": ts, "Es": Es, "SMYS": SMYS, "rho_s": rho_s,
        "tFBE": tFBE, "rhoFBE": rhoFBE, "tconc": tconc, "rho_conc": rho_conc,
        "d": d, "rho_sea": rho_sea, "mu_roller": mu_roller,
        "thetaPT": thetaPT, "LFL": LFL, "RB": RB, "ELPT": ELPT,
        "LPT": LPT, "ELWL": ELWL, "LMP": LMP, "RS": RS, "CL": CL,
    })
    result = run_validated_static_pipelay(preflight_inputs)
    return {
        "top_tension": result["top_tension_tonnef"],
        "top_tension_unit": "tonnef",
        "top_tension_kN": result["top_tension_kN"],
        "touchdown_stress_ratio": result["touchdown_stress_ratio"],
        "steel_barge_ratio": result["barge_steel_stress_ratio"],
        "assessment_status": result["assessment_status"],
        "preflight_status": "PASSED",
        "engineering_notice": "Preliminary inherited-model output only; no code acceptance or operational approval is implied.",
    }


if isinstance(GROQ_API_KEY, str):
    GROQ_API_KEY = GROQ_API_KEY.strip() or None

MODEL = DialogModel(GROQ_MODEL, GROQ_API_KEY) if GROQ_API_KEY else None
