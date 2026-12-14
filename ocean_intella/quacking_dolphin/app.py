"""Streamlit chat front-end for the Quacking Dolphin static pipelay agent.

This UI hardening does not change the legacy engineering solver or its equations.
"""
import streamlit as st
from langgraph.prebuilt import create_react_agent

from logic import MODEL, get_static_pipelay_res
from engineering_validation.chat_response import extract_assistant_text


st.set_page_config(page_title="Quacking Dolphin | Ocean Intella", page_icon="🐬")


SYSTEM_PROMPT = """You are Quacking Dolphin, an offshore pipeline installation engineering
assistant for preliminary static pipelay analysis. Collect missing engineering
inputs explicitly. Never invent inputs, design allowables, code compliance, or
solver results. Clearly label outputs as preliminary and require qualified
engineering review before design or offshore use."""


@st.cache_resource
def get_agent():
    # The chat history is passed explicitly on each turn. Avoid a process-global
    # MemorySaver with a hard-coded thread ID shared by all users.
    if MODEL is None:
        raise RuntimeError("OPENAI_API_KEY is not configured.")
    return create_react_agent(MODEL.openai_client, tools=[get_static_pipelay_res])


st.title("🐬 Quacking Dolphin")
st.caption("Preliminary static pipelay analysis · Human engineering review required")

if "messages" not in st.session_state:
    st.session_state.messages = [{"role": "system", "content": SYSTEM_PROMPT}]

for message in st.session_state.messages:
    if message["role"] in ("user", "assistant"):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

if MODEL is None:
    st.warning("LLM API key belum dikonfigurasi. Aplikasi berhasil dimuat, tetapi chat agent belum dapat digunakan.")
    st.caption(
        "Tambahkan OPENAI_API_KEY pada Streamlit Secrets atau environment variable, "
        "kemudian restart aplikasi. Jangan menyimpan API key di repository."
    )
    prompt = None
else:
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
            st.caption("Check the deployment logs and API-key configuration, then retry.")
