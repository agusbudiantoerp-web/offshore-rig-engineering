# Ocean Intella — Integrated Offshore Engineering Workbench

Ocean Intella is being developed as **one offshore engineering platform with two connected domains**. The original installation solvers are preserved while the new structural CAD/FEM workspace is developed alongside them.

## A. Offshore Structural Engineering

- Manual 3D CAD and structure templates for jacket and frame models.
- Joint/member geometry, profile and material assignment.
- Bolted/welded connection detail and preliminary screening.
- 3D frame FEM foundation, restraints and linear static analysis.
- Dead, live, wind, equivalent-static seismic and regular-wave Morison load cases.
- Member-force recovery, preliminary stress visualization, reports and exports.
- Independent analytical benchmarks, equilibrium audits and mesh/station refinement.

Open the corresponding Streamlit pages from the central workspace:
- Main Structure Model Builder
- Geometry Builder
- Connection Detail & Joint Design
- FEM Structural Analysis Foundation
- FEM Load Cases & Structural Response
- FEM Validation & Design Checks
- Offshore Structural Benchmarks

## B. Offshore Installation Engineering

The original Ocean Intella engine families remain in the repository and are being integrated progressively:

| Capability | Preserved repository assets | Workspace integration status |
|---|---|---|
| Static pipelay | Quacking Dolphin and pipelay optimization assets | Assistant workflow available; validation limitations remain |
| Robotic S-lay/J-lay | `ocean_intella/robotic_pipe/` | Legacy notebooks preserved; interactive workflow integration pending |
| Riser installation | Existing offshore installation research assets, where present | Inventory and integration assessment required |
| Umbilical installation | Original capability documented by project | Source-to-workflow mapping required |
| Davit and tandem lifting | Reviewed notebooks under `engineering_validation/reviewed_notebooks/` | Legacy models preserved; interactive workflow integration pending |
| OTEC pipe | `ocean_intella/OTEC_pipe/` | Legacy notebook preserved; interactive workflow integration pending |
| PDE pipe (6-DOF) | `ocean_intella/PDE_pipe/` | Legacy notebook preserved; numerical audit items remain |
| Pipelay initiation, abandonment & recovery | Related original research assets | Source-to-workflow mapping and validation required |
| Genetic-algorithm optimization | `ocean_intella/pipelay_profile_optimization/` | Original optimizer preserved; interactive workflow integration pending |

The Installation Engineering Hub identifies these source assets and their current integration state. **Preserved source code or a notebook is not represented as a completed, validated Streamlit module.** Where a source asset has not yet been located or mapped, the capability is marked for inventory rather than assumed to be implemented.

## Shared platform architecture

Both domains use a common Streamlit workspace and project governance concepts:

1. Project identity and design-basis references.
2. Input register, units and input maturity.
3. Traceable model inputs and solver-specific assumptions.
4. Validation evidence and calculation exports.
5. Independent engineering review and human approval.

Structural and installation engines remain separate calculation modules. They must not be forced into a shared solver or common physical assumptions where their governing equations, units, boundary conditions or validation requirements differ.

## Streamlit deployment

- Repository: `agusbudiantoerp-web/offshore-rig-engineering`
- Development branch: `audit/engineering-hardening`
- Main file: `ocean_intella/quacking_dolphin/app.py`
- Dependencies: `ocean_intella/quacking_dolphin/requirements.txt`

Configure Streamlit Community Cloud to use the development branch and main file above when validating this workspace. Add `GROQ_API_KEY` through Streamlit Secrets only when enabling the Quacking Dolphin agent. Never commit credentials.

## Engineering status and limitations

This is a development and research application. The current structural FEM is a 3D Euler–Bernoulli frame implementation, not shell/solid FEM. Advanced stress results are preliminary approximations; connection checks are preliminary screening. Nonlinear analysis, P-Delta, complete fatigue and buckling checks, validated tubular-joint capacities, and complete API RP 2A-LRFD/AISC 360-22 numerical implementations are not claimed as complete.

The original PDE, pipelay and lifting models have unresolved audit/validation items recorded in `engineering_validation/`. Do not silently alter inherited governing equations or interpret a passing software test as proof of physical validity or code compliance.

**All outputs remain REVIEW REQUIRED** until project-specific inputs, licensed design-basis clauses, independent verification and qualified engineer approval are complete. The platform does not provide operational authorization or execute offshore operations.
