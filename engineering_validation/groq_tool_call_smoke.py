"""Live Groq/LangGraph tool-call smoke test with the engineering solver stubbed.

Run from the repository root:
    python -m engineering_validation.groq_tool_call_smoke

Requires GROQ_API_KEY in the environment (or the same local config.py used by
Quacking Dolphin). The real static pipelay solver is never imported or called.
This verifies provider connectivity, tool-schema transmission, model tool-call
generation, LangGraph dispatch, and the tool result round-trip only.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "ocean_intella" / "quacking_dolphin"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

import logic


# This explicit sentinel proves that LangGraph dispatched the tool. The
# production engineering adapter is replaced in-memory before graph creation.
MOCK_RESULT = {
    "top_tension_kN": 1234.5,
    "top_tension_tonnef": 125.893,
    "touchdown_stress_ratio": 0.42,
    "barge_steel_stress_ratio": 0.37,
    "assessment_status": "MOCK_ONLY_NOT_AN_ENGINEERING_RESULT",
}
tool_dispatch: dict[str, Any] = {"called": False, "input": None}


def mock_validated_solver(inputs):
    """Capture the validated dataclass and return a non-engineering sentinel."""
    tool_dispatch["called"] = True
    if is_dataclass(inputs):
        tool_dispatch["input"] = asdict(inputs)
    elif hasattr(inputs, "model_dump"):
        tool_dispatch["input"] = inputs.model_dump()
    else:
        tool_dispatch["input"] = dict(vars(inputs))
    return MOCK_RESULT


def main() -> int:
    if not os.environ.get("GROQ_API_KEY") and not getattr(logic, "GROQ_API_KEY", None):
        print("FAIL: GROQ_API_KEY is not configured.")
        return 2
    if logic.MODEL is None:
        print("FAIL: Groq model client was not initialized.")
        return 2

    # Patch only the adapter function imported by logic.py. The legacy solver
    # module is not imported, and no engineering calculation is performed.
    logic.run_validated_static_pipelay = mock_validated_solver

    agent = create_react_agent(
        logic.MODEL.openai_client,
        tools=[logic.get_static_pipelay_res],
    )

    values = {
        "ODs": 761.0,
        "ts": 35.5,
        "Es": 210.0,
        "SMYS": 358.0,
        "rho_s": 7850.0,
        "tFBE": 0.0,
        "rhoFBE": 1300.0,
        "tconc": 0.0,
        "rho_conc": 2250.0,
        "d": 700.0,
        "rho_sea": 1025.0,
        "mu_roller": 0.0,
        "thetaPT": 3.0,
        "LFL": 116.0,
        "RB": 150.0,
        "ELPT": 8.0,
        "LPT": 10.0,
        "ELWL": 6.0,
        "LMP": 5.0,
        "RS": 135.0,
        "CL": 60.0,
    }
    request = (
        "For a software integration test only, call the tool "
        "get_static_pipelay_res exactly once using every supplied value. "
        "Do not calculate or alter any input. After the tool returns, state "
        "that this was a mocked software test and not an engineering result. "
        "Inputs (units are defined in the tool schema): "
        + json.dumps(values, separators=(",", ":"))
    )

    try:
        result = agent.invoke(
            {
                "messages": [
                    SystemMessage(
                        content=(
                            "You are running a software-only integration test. "
                            "Call the requested tool once with the supplied inputs. "
                            "Do not claim this is a real engineering analysis."
                        )
                    ),
                    HumanMessage(content=request),
                ]
            },
            config={"recursion_limit": 6},
        )
    except Exception as exc:  # Do not print request headers or credential data.
        print(f"FAIL: Groq/LangGraph invocation failed: {type(exc).__name__}: {exc}")
        return 1

    if not tool_dispatch["called"]:
        print("FAIL: The model did not dispatch the registered tool.")
        return 1

    messages = result.get("messages", [])
    final_text = ""
    for message in reversed(messages):
        if getattr(message, "type", None) == "ai" and isinstance(
            getattr(message, "content", None), str
        ):
            final_text = message.content
            break

    print("PASS: Groq responded and LangGraph dispatched get_static_pipelay_res.")
    print("PASS: Tool returned the deterministic MOCK_ONLY result.")
    print("PASS: Production static pipelay solver was not called.")
    print(f"Model: {logic.GROQ_MODEL}")
    print("Captured tool inputs:")
    print(json.dumps(tool_dispatch["input"], indent=2))
    print("Mock tool result:")
    print(json.dumps(MOCK_RESULT, indent=2))
    print("Assistant response:")
    print(final_text or "(No final text response returned.)")
    print(
        "\nSCOPE: provider/tool-call plumbing only; not a Streamlit UI test, "
        "numerical solver test, or engineering validation."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
