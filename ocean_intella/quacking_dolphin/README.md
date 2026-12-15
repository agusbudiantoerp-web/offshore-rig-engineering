# Quacking Dolphin — Groq-backed static pipelay assistant

Quacking Dolphin provides a natural-language interface to the preliminary static
pipelay tool. The configured LLM provider is **Groq only**; the application uses
Groq's OpenAI-compatible API endpoint and the `openai/gpt-oss-120b` model.

## Run locally (Windows PowerShell)

From the repository root:

```powershell
python -m pip install -r ocean_intella/quacking_dolphin/requirements.txt
Copy-Item .streamlit/secrets.toml.example .streamlit/secrets.toml
# Edit .streamlit/secrets.toml and set GROQ_API_KEY, or set it in this shell:
$env:GROQ_API_KEY = "your-groq-key"
streamlit run ocean_intella/quacking_dolphin/app.py
```

Alternatively, create `ocean_intella/quacking_dolphin/config.py` locally with:

```python
GROQ_API_KEY = "your-groq-key"
```

That local config file must remain untracked. Never commit or share API credentials.

## Safe Groq tool-call smoke test

To verify Groq connectivity and LangGraph tool dispatch without executing the
legacy engineering solver, run this from the repository root:

```powershell
python -m engineering_validation.groq_tool_call_smoke
```

The smoke test replaces the production adapter in memory with a deterministic
mock result. A passing result proves only provider connectivity, tool-schema
transmission, model tool-call generation, LangGraph dispatch and result
round-trip. It is **not** a Streamlit UI test, numerical solver test, or
engineering validation.

## Streamlit Community Cloud

- App entry point: `ocean_intella/quacking_dolphin/app.py`.
- Dependency file: `ocean_intella/quacking_dolphin/requirements.txt`.
- Add `GROQ_API_KEY` in the app's Secrets settings. The example format is in
  `.streamlit/secrets.toml.example`; local secrets are git-ignored.
- The UI and returned model ratios are preliminary only. Qualified engineering
  review remains mandatory before any design or offshore use.

The numerical model has unresolved validation items documented in
`engineering_validation/APPLICATION_TEST_READINESS.md`. The application must
not be treated as design-approved or operationally ready.
