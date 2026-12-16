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
Original solver assets are preserved and integrated progressively without silently changing inherited equations.

| Capability | Source / status |
|---|---|
| Static pipelay | Quacking Dolphin assistant available; audit/validation limitations remain |
| Robotic S-lay/J-lay | `ocean_intella/robotic_pipe/`; legacy assets preserved, interactive integration pending |
| Pipelay optimization | `ocean_intella/pipelay_profile_optimization/`; optimizer integration pending |
| Riser / umbilical | Source mapping and solver validation required |
| Davit / single-vessel / tandem lifting | Reviewed notebook assets preserved; interactive integration pending |
| OTEC | `ocean_intella/OTEC_pipe/`; legacy notebook preserved |
| PDE (6-DOF) | `ocean_intella/PDE_pipe/`; legacy notebook preserved, numerical audit items remain |
| Initiation / abandonment / recovery | Source mapping and validation required |

The Installation Engineering Hub records source and integration status. A preserved notebook is not a completed, validated interactive module.

## C. Onshore Structural Engineering — Pipe Rack
The Onshore Pipe Rack Engineering page routes projects into the same canonical geometry and FEM workflow used by the structural domain:
- Define rack arrangement, grid lines, bay spacing, elevations and support concept.
- Model columns, transverse/longitudinal beams and bracing.
- Assign PIPE or BOX/RHS/SHS profiles and project material data.
- Define restraints and structural load cases.
- Review member actions, preliminary stresses, equilibrium and refinement evidence.
- Connect project metadata, design basis and calculation exports to the shared project workflow.

**Important scope boundary:** the current frame FEM does not replace piping flexibility/stress analysis. Thermal anchor/guide/friction reactions, nozzle loads, hydrotest/operating loads and other piping reactions must be provided by a verified piping analysis and reconciled into the structural load register. Pipe support design, piping-code checks, fire/blast and jurisdiction-specific building-code compliance are not claimed as implemented.

## Shared project management and reporting
All three domains use common project identity, design-basis references, input register, units/maturity, traceable solver inputs, validation evidence, calculation exports and independent human review. Domain-specific solvers retain their own equations, units, assumptions and boundary conditions; adapters must preserve legacy equations and be covered by regression benchmarks.

## Streamlit deployment
- Repository: `agusbudiantoerp-web/offshore-rig-engineering`
- Development branch: `audit/engineering-hardening`
- Main file: `ocean_intella/quacking_dolphin/app.py`
- Dependencies: `ocean_intella/quacking_dolphin/requirements.txt`

Configure Streamlit Community Cloud to use the branch and entry point above when validating. Never commit credentials.

## Engineering status and limitations
The structural FEM is a 3D Euler–Bernoulli frame implementation, not shell/solid FEM. Advanced stress and connection results are preliminary screening. Nonlinear analysis, P-Delta, complete fatigue/buckling checks, validated tubular-joint capacities, complete API RP 2A-LRFD/AISC 360-22 numerical implementations, and dedicated piping flexibility analysis are not claimed as complete.

Do not interpret passing software tests as proof of physical validity or code compliance. **All outputs remain REVIEW REQUIRED** until project-specific inputs, licensed design-basis clauses, independent verification and qualified engineer approval are complete. The platform does not authorize construction or offshore operations.
