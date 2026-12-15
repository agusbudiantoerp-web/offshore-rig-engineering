"""Quacking Dolphin static pipelay assistant page."""
import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_DIR.parents[1]
for _path in (APP_DIR, REPO_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
from langchain.agents import create_agent

from logic import (
    GROQ_MODEL,
    MODEL,
    get_static_pipelay_res,
    preflight_static_pipelay_inputs,
)
from engineering_validation.chat_response import extract_assistant_text


st.set_page_config(page_title="Quacking Dolphin | Pipelay Assistant", page_icon="🐬", layout="wide")


SYSTEM_PROMPT = """You are Quacking Dolphin, an offshore pipeline installation engineering
assistant for preliminary static pipelay analysis. Collect missing engineering inputs explicitly. The complete static-pipelay tool
requires 21 parameters. Ask for missing values in a compact grouped checklist;
never invent defaults or silently convert units. Confirm units before tool calls.
Use preflight_static_pipelay_inputs first. Only call get_static_pipelay_res after
preflight reports INPUT_CHECKS_PASSED_ONLY. If preflight rejects inputs, explain
the listed issues and request corrected values. Never claim preflight validates
the engineering model or establishes code compliance. Never invent inputs,
design allowables, code compliance, or solver results. Clearly label outputs as preliminary and require qualified
engineering review before design or offshore use.

When reporting the live static-pipelay tool result:
- Preserve the returned units exactly. State top tension in tonne-force (tonnef)
  and kN as separately labelled values; never treat them as interchangeable.
- Describe touchdown and barge stress ratios as model-reported ratios only.
  They are not code acceptance checks or verified design allowables.
- Disclose that the inherited stress interaction is a zero-shear plane-stress
  expression. Shear stress, external-pressure transfer assumptions, coating/load
  transfer, ovalization, residual stress, and installation allowables have not
  been independently validated in this workspace.
- Disclose that the finite-friction roller recurrence has not been independently
  validated. The inherited solver has no explicit sliding-direction selector,
  so applicability to deployment versus recovery is also unverified. A successful
  pre-flight check only screens input geometry and selected numerical
  singularities; it does not validate the friction law or travel direction.
- Never infer PASS, SAFE, FIT FOR PURPOSE, or operational approval from a
  finite solver result or from the PRELIMINARY_ONLY status.
- Pipe dimensions and coating thicknesses are in mm; Young's modulus is in GPa;
  SMYS is in MPa; densities are in kg/m3; water depth and vessel/stinger geometry
  are in m; angles are in degrees; roller friction coefficient is dimensionless.
- If a user supplies a value in another unit, explicitly convert it and state the
  conversion before tool execution. If the source unit is unclear, ask.
- Required inputs are ODs, ts, Es, SMYS, rho_s, tFBE, rhoFBE, tconc, rho_conc,
  d, rho_sea, mu_roller, thetaPT, LFL, RB, ELPT, LPT, ELWL, LMP, RS, and CL.
- Call preflight_static_pipelay_inputs before the solver. A preflight pass is
  only a numerical/input screen, not engineering validation.
- If a requested input is absent or ambiguous, ask for it instead of assuming.
"""


@st.cache_resource
def get_agent():
    # The chat history is passed explicitly on each turn. Avoid a process-global
    # MemorySaver with a hard-coded thread ID shared by all users.
    if MODEL is None:
        raise RuntimeError("GROQ_API_KEY is not configured.")
    return create_agent(
        MODEL.openai_client,
        tools=[preflight_static_pipelay_inputs, get_static_pipelay_res],
        system_prompt=SYSTEM_PROMPT,
    )


st.title("🐬 Quacking Dolphin")
st.caption("Preliminary static pipelay analysis · Human engineering review required")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    if message["role"] in ("user", "assistant"):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

if MODEL is None:
    st.warning("Groq API key belum dikonfigurasi. Aplikasi berhasil dimuat, tetapi chat agent belum dapat digunakan.")
    st.caption(
        "Tambahkan GROQ_API_KEY pada Streamlit Secrets atau environment variable, "
        "kemudian restart aplikasi. Jangan menyimpan API key di repository."
    )
    prompt = None
else:
    st.caption(f"LLM provider: Groq · Model: {GROQ_MODEL}")
    prompt = st.chat_input("Describe the pipelay case or ask a question")

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            agent = get_agent()
            result = agent.invoke({"messages": st.session_state.messages})
            response = extract_assistant_text(
                result.get("messages") if isinstance(result, dict) else None
            )
            st.markdown(response)
            st.session_state.messages.append(
                {"role": "assistant", "content": response}
            )
        except Exception:
            st.error("The analysis agent could not complete this request.")
            st.caption("Check the deployment logs and Groq API-key configuration, then retry.")
