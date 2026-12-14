import langchain_openai
from pydantic import BaseModel, ConfigDict, Field
from langchain_core.tools import tool
import os

# Keep local config.py support, but also allow secure deployment configuration
# through an environment variable or Streamlit Community Cloud secrets.
try:
    from config import OPENAI_API_KEY
except ImportError:
    OPENAI_API_KEY = None

if not OPENAI_API_KEY:
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    try:
        import streamlit as st
        OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY")
    except Exception:
        OPENAI_API_KEY = None

if not OPENAI_API_KEY:
    raise RuntimeError(
        "OPENAI_API_KEY is not configured. Set it in the deployment secrets "
        "or as an environment variable; do not commit API keys to Git."
    )
import sys
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from engineering_validation.pipelay_guardrails import StaticPipelayInputs
from engineering_validation.static_pipelay_adapter import run_validated_static_pipelay


class DialogModel:
    openai_client= None
    _model= None

    def __init__(self, model, api_key_):
        self._model = model
        self._key = api_key_
        self.openai_client = langchain_openai.ChatOpenAI(model=self._model, openai_api_key=self._key)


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
    RB: float = Field(..., description="Radius of over-bend curve  between stinger and straight section of firing line, [m]")
    ELPT: float = Field(..., description="Height of Point of Tangent above  Reference Point (sternpost at keel level),[m]")
    LPT: float = Field(..., description="Horizontal distance between Point of Tangent and Reference Point, [m]")
    ELWL: float = Field(..., description="Elevation of Water Level above Reference Point, [m]")
    LMP: float = Field(..., description="Horizontal distance between Reference Point and Marriage Point, [m]")
    RS: float = Field(..., description="Stinger radius, [m]")
    CL: float = Field(..., description="Chord length of the stinger between the Marriage Point and the Lift-Off Point at the second from last roller , [m]")


@tool(args_schema=StaticAnInput)
def get_static_pipelay_res(ODs, ts, Es, SMYS, rho_s, tFBE, rhoFBE, tconc, rho_conc, d,
                            rho_sea, mu_roller, thetaPT, LFL, RB, ELPT, LPT, ELWL, LMP, RS, CL):
    """Static analysis for pipelay offshore operation.
        Default parameters if not specified by user:
        ODs = 761,
        ts = 761-690,
        Es = 210,
        SMYS =358,
        rho_s = 7850,
        tFBE = 0,
        rhoFBE = 1300,
        tconc = 0 ,
        rho_conc = 2250,
        d =  700,
        rho_sea = 1025,
        mu_roller = 0.1,
        thetaPT = 3,
        LFL = 116,
        RB = 150,
        ELPT = 8,
        LPT = 10,
        ELWL = 6,
        LMP = 5,
        RS = 135,
        CL = 60
        """
    preflight_inputs = StaticPipelayInputs(
        ODs=ODs, ts=ts, Es=Es, SMYS=SMYS, rho_s=rho_s,
        tFBE=tFBE, rhoFBE=rhoFBE, tconc=tconc, rho_conc=rho_conc,
        d=d, rho_sea=rho_sea, mu_roller=mu_roller, thetaPT=thetaPT,
        LFL=LFL, RB=RB, ELPT=ELPT, LPT=LPT, ELWL=ELWL, LMP=LMP,
        RS=RS, CL=CL,
    )
    result = run_validated_static_pipelay(preflight_inputs)
    return {
        "top_tension": result["top_tension_tonnef"],
        "top_tension_unit": "tonnef",
        "top_tension_kN": result["top_tension_kN"],
        "touchdown_stress_ratio": result["touchdown_stress_ratio"],
        "steel_barge_ratio": result["barge_steel_stress_ratio"],
        "assessment_status": result["assessment_status"],
    }

MODEL = DialogModel("gpt-4o-mini", OPENAI_API_KEY)
