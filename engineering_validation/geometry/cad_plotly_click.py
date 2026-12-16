"""Local Streamlit component for reliable Plotly 3D click events."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit.components.v1 as components

_COMPONENT_DIR = Path(__file__).with_name("cad_plotly_component")
_component = components.declare_component(
    "offshore_rig_cad_plotly_click",
    path=str(_COMPONENT_DIR),
)


def cad_plotly_click(figure: Any, *, key: str, mode: str, height: int = 680) -> list[dict]:
    """Render a Plotly figure and return full point data from actual browser clicks."""
    value = _component(
        plot_obj=figure.to_json(),
        height=int(height),
        mode=str(mode),
        key=key,
        default=[],
    )
    return value if isinstance(value, list) else []
