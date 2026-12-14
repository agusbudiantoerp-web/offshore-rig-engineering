import langchain_openai
from pydantic import BaseModel, ConfigDict, Field
from langchain_core.tools import tool
from typing import Union, Dict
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
from langchain_core.messages import HumanMessage
import numpy as np
import sys
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from engineering_validation.pipelay_guardrails import (
    StaticPipelayInputs,
    validate_static_pipelay_inputs,
)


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
    input_issues = validate_static_pipelay_inputs(preflight_inputs)
    if input_issues:
        raise ValueError("Static pipelay pre-flight rejected the inputs: " + " ".join(input_issues))

    Pi = 3.14
    As = Pi / 4 * (ODs ** 2 - (ODs - 2 * ts) ** 2)
    # Is =Pi/64 * (ODs**4 - (ODs - 2*ts)**4)
    AFBE = Pi / 4 * ((ODs + 2 * tFBE) ** 2 - ODs ** 2)
    Aconc = Pi / 4 * ((ODs + 2 * tFBE + 2 * tconc) ** 2 - (ODs + 2 * tFBE) ** 2)
    Dhyd = ODs + 2 * tFBE + 2 * tconc
    Ms = As * rho_s / 10 ** 6
    g = 9.81
    Ws = Ms * g
    MFBE = AFBE * rhoFBE / 10 ** 6
    WFBE = MFBE * g
    Mconc = Aconc * rho_conc / 10 ** 6
    Wconc = Mconc * g
    Vsea = Pi / 4 * Dhyd ** 2
    # Msea = Vsea*rho_sea/10**6
    Wsea = Vsea * rho_sea * g / 10 ** 6
    Wair = Wconc + WFBE + Ws
    Wsub = Wconc + WFBE + Ws - Wsea
    xob = RB * np.sin(np.deg2rad(thetaPT))
    ELob = ELPT + RB - np.sqrt(RB ** 2 - xob ** 2)
    ELMP = ELob - RB + np.sqrt(RB ** 2 - (LPT + xob - LMP) ** 2)
    thetaMP = np.arcsin((LPT + xob - LMP) / RB)
    thetaMP = np.rad2deg(thetaMP)
    xos = RS * np.sin(np.deg2rad(thetaMP))
    ELos = ELMP + RS - np.sqrt(RS ** 2 - xos ** 2)
    thetaS = 2 * np.arcsin(CL / (2 * RS))
    thetaS = np.rad2deg(thetaS)
    thetaWL = np.arccos(1 - (ELos - ELWL) / RS)
    thetaWL = np.rad2deg(thetaWL)

    thetaLO = thetaMP + thetaS
    #     print(thetaLO)
    hLO = RS * (1 - np.cos(np.deg2rad(thetaLO))) - (ELos - ELWL)
    TLO = Wsub * (d - hLO) / (1 - np.cos(np.deg2rad(thetaLO)))
    H = TLO - Wsub * (d - hLO)
    # Ls = H/Wsub *np.tan(np.deg2rad(thetaLO))
    # LTD = H/Wsub *math.asinh(np.tan(np.deg2rad(thetaLO)))
    # RC = H/Wsub *math.cosh( Wsub*LTD/H)**2
    RTD = H / Wsub

    def T2(T1, phi1, phi2, mu, w, R):
        num = 2 * T1 + R * w * (mu * (np.sin(np.deg2rad(phi1)) - np.sin(np.deg2rad(phi2))) - np.cos(np.deg2rad(phi1)) +
                                np.cos(np.deg2rad(phi2))) - T1

        den = 1 - mu * np.sin(np.deg2rad((phi1 - phi2) / 2))

        return num / den

    TWL = T2(TLO, thetaLO, thetaWL, mu_roller, Wsub, RS)
    TMP = T2(TWL, thetaWL, thetaMP, mu_roller, Wair, RS)
    TPT = T2(TMP, thetaMP, thetaPT, mu_roller, Wair, RB)
    Ttens = LFL * Wair * (np.sin(np.deg2rad(thetaPT)) + mu_roller * np.cos(np.deg2rad(thetaPT))) + TPT
    # print(Ttens/1000*0.1019716213)
    Fa = H
    sigmaTDa = Fa / As
    sigmaTDe = -(rho_sea * d * g) * Dhyd ** 2 / (4 * ODs * ts)
    sigmaTDb = Es / RTD * ODs / 2
    sigmaTDh = -(rho_sea * d * g) * ODs / (2 * ts)
    sigmaTDlt = sigmaTDa + sigmaTDb + sigmaTDe / 1000000
    sigmaTDlb = sigmaTDa - sigmaTDb + sigmaTDe / 1000000
    sigmaTD = max(np.sqrt(sigmaTDlt ** 2 + (sigmaTDh / 1000000) ** 2 - (sigmaTDh / 1000000) * sigmaTDlt),
                  np.sqrt(sigmaTDlb ** 2 + (sigmaTDh / 1000000) ** 2 - (sigmaTDh / 1000000) * sigmaTDlb))
    # print(sigmaTD/SMYS)
    sigmaLOa = TLO / As
    sigmaLOe = -(rho_sea * hLO * g) * Dhyd ** 2 / (4 * ODs * ts)
    sigmaLOb = Es / RS * ODs / 2
    sigmaLOh = -(rho_sea * hLO * g) * ODs / (2 * ts)
    sigmaLOlt = sigmaLOa - sigmaLOb + sigmaLOe / 1000000
    sigmaLOlb = sigmaLOa + sigmaLOb + sigmaLOe / 1000000
    sigmaLO = max(np.sqrt(sigmaLOlt ** 2 + (sigmaLOh / 1000000) ** 2 - (sigmaLOh / 1000000) * sigmaLOlt),
                  np.sqrt(sigmaLOlb ** 2 + (sigmaLOh / 1000000) ** 2 - (sigmaLOh / 1000000) * sigmaLOlb))
    sigmaWLa = TWL / As
    sigmaWLb = Es / RS * ODs / 2
    sigmaWL = sigmaWLa + sigmaWLb
    # print(sigmaWL/SMYS)
    sigmaMPa = TMP / As
    sigmaMPb = Es / min(RS, RB) * ODs / 2
    sigmaMP = sigmaMPa + sigmaMPb
    # print(sigmaMP/SMYS)
    sigmaPTa = TPT / As
    sigmaPTb = Es / RB * ODs / 2
    sigmaPT = sigmaPTa + sigmaPTb
    # print(sigmaPT/SMYS)
    # Total tensioner requirements to recover pipe onboard
    Ttens_tonnef = Ttens / 1000 * 0.1019716213  # [tonnef]

    # Steel stress at touchdown, aim for < 60%
    TTS_ratio = sigmaTD / SMYS

    # Maximum steel stress at barge, aim for < 90%
    TopS_ratio = max(sigmaLO, sigmaWL, sigmaMP, sigmaPT) / SMYS

    return {"top_tension":Ttens_tonnef,
            "touchdown_stress_ratio":TTS_ratio,
            "steel_barge_ratio": TopS_ratio}


MODEL = DialogModel("gpt-4o-mini", OPENAI_API_KEY)
