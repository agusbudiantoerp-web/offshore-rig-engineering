### Quacking Dolphin - LLM Agent to perform static pipelay analysis

You can communicate in natural language with the agent. To run: *** streamlit run app.py ***
  
<img width="797" height="640" alt="Screenshot 2025-10-07 at 11 25 24" src="https://github.com/user-attachments/assets/b4def3e8-f459-44ce-aa2f-f605c098e028" />



## Run locally

From the repository root:

```powershell
python -m pip install -r ocean_intella/quacking_dolphin/requirements.txt
Copy-Item .streamlit\\secrets.toml.example .streamlit\\secrets.toml  # then edit the key locally
# Or set $env:OPENAI_API_KEY instead
streamlit run ocean_intella/quacking_dolphin/app.py
```

Alternatively, create `ocean_intella/quacking_dolphin/config.py` locally with
`OPENAI_API_KEY = "your-key"`. That file is intentionally git-ignored; never
commit credentials.

## Streamlit Community Cloud

- Set the app entry point to `ocean_intella/quacking_dolphin/app.py`.
- Set the dependency file to `ocean_intella/quacking_dolphin/requirements.txt`.
- Add `OPENAI_API_KEY` in the app's Secrets settings. The example format is in
  `.streamlit/secrets.toml.example`; for local use, copy it to
  `.streamlit/secrets.toml` and edit the key. That local file is git-ignored.
- The app labels results as preliminary. Qualified engineering review remains
  mandatory before any design or offshore use.

The chat UI and deployment configuration have received static source checks only.
The Streamlit app and numerical solver have not been executed as part of this audit.

The live tool schema preserves fractional numeric engineering inputs (for example,
pipe diameters and wall thicknesses with decimal precision), rejects non-finite
values, and calls the shared static-pipelay pre-flight guard before evaluating
the inherited equations. This input gate does not validate or certify those
equations and does not change their numerical formulation.
