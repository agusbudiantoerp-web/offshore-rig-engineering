# Ocean Intella — Integrated Engineering Workbench

Ocean Intella is being developed as **one engineering platform with three connected domains**: Offshore Structural Engineering, Offshore Installation Engineering and Onshore Structural Engineering. Project management, input traceability and reporting are shared; calculation engines remain specific to their engineering disciplines.

## A. Offshore Structural Engineering
- Manual 3D CAD and jacket/frame templates.
- Joint/member geometry, profile and material assignment.
- Bolted/welded connection detail and preliminary screening.
- 3D frame FEM, restraints and linear static analysis.
- Dead, live, wind, equivalent-static seismic and regular-wave Morison load cases.
- Member-force recovery, preliminary stress visualization, reports and exports.
- Independent analytical benchmarks, equilibrium audits and mesh/station refinement.

## B. Offshore Installation Engineering

### Stage 1 — Robotic S-lay/J-lay and Pipelay Optimization

A dedicated workspace is available at `pages/12_Robotic_Pipelay_And_Optimization.py`.

#### S-lay v8a/v8b source audit
- Original notebooks remain preserved under `ocean_intella/robotic_pipe/`.
- Source-to-variable mapping, SI/unit conventions, source identity and saved-output baseline evidence are recorded in `engineering_validation/ROBOTIC_SLAY_SOURCE_TO_VARIABLE_MAP.md`.
- Historical baseline snapshots and an analytical initial-catenary mesh reference (N=12/24/42) are in `engineering_validation/fixtures/robotic_slay_saved_baseline.json`; the catenary mesh comparison is geometry-only, not dynamic-response convergence, and saved notebook artifacts are not fresh reproducibility evidence.
- `engineering_validation/robotic_slay_adapter.py` creates an in-memory parameterized copy of the original v8a notebook. It substitutes declared input assignments and optional `solve_ivp` tolerances/max-step only; it does not rewrite governing equation cells or modify the original notebook file.
- v8a dynamic force recovery now uses `diff(us.t)` for each adaptive solver interval and interval-midpoint timestamps; only post-processing cells 141, 142, 146, 147 and 149 are patched in the in-memory notebook copy. Governing equations and the original notebook remain unchanged.
- A dedicated manually dispatched GitHub Actions workflow (`.github/workflows/robotic-slay-long-run.yml`) runs one selected mesh/time-step case with up to six hours, and uploads JSON, CSV response history, PDF calculation report and provenance artifacts. The first baseline/sensitivity execution has not yet been run.
- The v8a notebook's stored 12-segment run took about 26 minutes. Dynamic baseline reproduction and mesh/time-step sensitivity remain NOT RUN until the long-run workflow produces reviewable artifacts.
- v8b stinger coupling remains blocked. A controlled force-assembly proposal and sign/virtual-work, static-convergence, contact, mesh and dynamic acceptance gates are documented in `engineering_validation/ROBOTIC_SLAY_V8B_STINGER_COUPLING_PROPOSAL.md`.
- v8b stinger execution is blocked: `stinger_state()` and `tau_stinger()` are defined, but `tau_stinger` is not assembled into `static_func()` or `dynamic_func()`. A stored v8b dynamic execution ended in `KeyboardInterrupt` inside `numdifftools`.
- The v8a dynamic force post-processing uses a constant `dt` despite adaptive, non-uniform `solve_ivp` time samples. Recovered dynamic force is provisional pending correction/validation.

#### Static pipelay and project GA
- The original static solver `ocean_intella/pipelay_profile_optimization/static_pipelay.py` remains unchanged.
- Existing validated input adapter and unit contract are retained.
- `engineering_validation/pipelay_ga_project_adapter.py` connects project pipe/environment inputs, explicit nine-variable search bounds, objective, stress-ratio screening constraints, GA configuration and reproducible run identity.
- The project GA adapter calls the preserved static solver via `run_validated_static_pipelay` and uses the original DEAP elitism helper. The legacy optimizer script remains unchanged.
- JSON calculation records and PDF report exports are available from the Streamlit workspace.
- The original static solver's first result is numerically kN despite the historical local variable name `Ttens_tonnef`.

#### J-lay
A recursive tree search of the development branch and repository code searches for `J-lay`, `J Lay pipelay`, `JLAY` and `lay tower` did not identify a J-lay solver source. This is a bounded repository search only. J-lay remains **SOURCE MAPPING REQUIRED**; no S-lay solver is relabelled as J-lay.

### Remaining installation engines
| Capability | Source / status |
|---|---|
| Riser / umbilical | Source mapping and solver validation required |
| Davit / single-vessel / tandem lifting | Reviewed notebook assets preserved; interactive integration pending |
| OTEC | `ocean_intella/OTEC_pipe/`; legacy notebook preserved |
| PDE (6-DOF) | `ocean_intella/PDE_pipe/`; legacy notebook preserved, numerical audit items remain |
| Initiation / abandonment / recovery | Source mapping and validation required |

## C. Onshore Structural Engineering — Pipe Rack
The Onshore Pipe Rack Engineering page routes projects into the same canonical geometry and FEM workflow:
- Define rack arrangement, grid lines, bay spacing, elevations and support concept.
- Model columns, transverse/longitudinal beams and bracing.
- Assign PIPE or BOX/RHS/SHS profiles and project material data.
- Define restraints and structural load cases.
- Review member actions, preliminary stresses, equilibrium and refinement evidence.
- Connect project metadata, design basis and calculation exports to shared project workflow.

**Important scope boundary:** current frame FEM does not replace piping flexibility/stress analysis. Thermal anchor/guide/friction reactions, nozzle loads, hydrotest/operating loads and other piping reactions must be provided by a verified piping analysis and reconciled into the structural load register. Pipe support design, piping-code checks, fire/blast and jurisdiction-specific building-code compliance are not claimed as implemented.

## Shared project management and reporting
- Shared project setup records project identity, engineering domains, phase, revision, design-basis references and input maturity.
- Project identity is attached to the pipelay GA and S-lay calculation records.
- Domain adapters preserve solver-specific units, assumptions, equations and boundary conditions.
- JSON records and PDF reports carry source identity, inputs, solver settings, objectives/constraints, outputs and limitations.
- Current project setup is session-scoped; persistent database storage and multi-user revision control are not yet implemented.

## Streamlit deployment
- Repository: `agusbudiantoerp-web/offshore-rig-engineering`
- Development branch: `audit/engineering-hardening`
- Main file: `ocean_intella/quacking_dolphin/app.py`
- Main app dependencies: `ocean_intella/quacking_dolphin/requirements.txt`

Configure Streamlit Community Cloud to use the branch and entry point above when validating. Never commit credentials.

## Engineering status and limitations
The structural FEM is a 3D Euler–Bernoulli frame implementation, not shell/solid FEM. Advanced stress and connection results are preliminary screening. Nonlinear analysis, P-Delta, complete fatigue/buckling checks, validated tubular-joint capacities, complete API RP 2A-LRFD/AISC 360-22 numerical implementations, and dedicated piping flexibility analysis are not claimed as complete.

For pipelay, the static solver's friction direction and free-body derivation remain unresolved; GA stress-ratio limits are inherited screening thresholds, not code acceptance criteria. Dynamic S-lay response, v8b stinger coupling, and mesh/time-step convergence require independent validation. Passing software tests does not prove physical validity or code compliance.

**All outputs remain REVIEW REQUIRED** until project-specific inputs, licensed design-basis clauses, independent verification and qualified engineer approval are complete. The platform does not authorize construction or offshore operations.
