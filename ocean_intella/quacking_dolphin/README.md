# Offshore RIG Engineering — Streamlit Workspace

The primary user interface for this repository is a multi-page Streamlit
application. The home page is the workspace hub; engineering engines remain
separate Python modules so numerical logic can be tested independently.

## Streamlit entry point

- **Main app:** `ocean_intella/quacking_dolphin/app.py`
- **Dependencies:** `ocean_intella/quacking_dolphin/requirements.txt`
- **Structural module:** `pages/1_Offshore_Structural_Benchmarks.py`
- **Pipelay assistant:** `pages/2_Quacking_Dolphin_Pipelay_Assistant.py`

## Deploy on Streamlit Community Cloud

1. Create or open the app in Streamlit Community Cloud.
2. Select repository `agusbudiantoerp-web/offshore-rig-engineering`.
3. Select branch `audit/engineering-hardening` while validating this development version.
4. Set the main file path to `ocean_intella/quacking_dolphin/app.py`.
5. Confirm the dependency file is `ocean_intella/quacking_dolphin/requirements.txt` (Streamlit detects the requirements file beside the entry point).
6. Deploy the app.

The structural benchmark page can be opened without an LLM credential. To enable
the Quacking Dolphin agent, add `GROQ_API_KEY` in the app's Streamlit Secrets.
Never commit API credentials to the repository.

## Current modules

### Offshore Structural Benchmarks
- Illustrative fixed-leg jacket geometry and member-wise Morison loads.
- Hollow tubular 3D visualization; wall thickness slider is a visual assumption.
- Consistent 3D beam load projection and nodal equilibrium diagnostics.
- Jack-up finite-depth spectral reference scenarios.

### Quacking Dolphin — Pipelay Assistant
- Groq-backed natural-language interface to preliminary static pipelay analysis.
- Requires `GROQ_API_KEY` in Streamlit Secrets.
- A successful tool call is not design verification or operational approval.

## Engineering limitations

The workspace is a development and research application. Demonstration geometry,
wave conditions, hydrodynamic coefficients, material data, and visual section
thickness are not project-approved inputs. Structural load projection does not
yet provide a stiffness solution, support reactions, stress, fatigue, or code
checks. The inherited pipelay model has unresolved validation items documented
in `engineering_validation/APPLICATION_TEST_READINESS.md`.

All outputs require independent qualified engineering review before design or
offshore use. The app does not execute orders or provide operational approval.
