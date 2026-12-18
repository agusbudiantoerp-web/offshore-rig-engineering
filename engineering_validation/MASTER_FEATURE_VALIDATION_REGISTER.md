# Master Feature Validation Register — Ocean Intella Offshore RIG Engineering

**Audit baseline:** 2026-12-16  
**Repository:** `agusbudiantoerp-web/offshore-rig-engineering`  
**Validation branch:** `audit/engineering-hardening`  
**Application entrypoint:** `ocean_intella/quacking_dolphin/app.py`  
**Validation policy:** no blanket feature-complete or API-compliant claim. A feature is PASS only after its defined acceptance checks and evidence are recorded. UI presence alone is not proof of engineering correctness.

## 1. Executive status

- **Overall platform:** PARTIAL IMPLEMENTATION — REVIEW REQUIRED.
- **Latest CI baseline:** PASS, 4/4 jobs on commit `f9c5e4728b85edd0c126dade1114a24f9ed98ee2`: unit tests, manual CAD browser interaction, OpenSCAD CAD reference, Streamlit startup smoke. [Run 49918339759](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49918339759).
- **Manual CAD browser scenario confirmed:** place two nodes, connect one element, publish to shared geometry register.
- **Engineering code basis:** API RP 2A-LRFD Second Edition (August 2019), reaffirmed July 2024; LRFD selected.
- **No merge to main is authorized by this register.**
- CI success is repository test evidence, not independent engineering certification or proof of production deployment.

## 2. Status definitions

| Status | Meaning |
|---|---|
| NOT STARTED | No validation execution/evidence recorded yet. |
| PASS | Acceptance criteria passed with reproducible evidence. |
| FAIL | A defined acceptance criterion failed. |
| PARTIAL | Some intended functionality exists, but coverage or validation is incomplete. |
| NOT IMPLEMENTED | Capability is absent or explicitly out of scope. |
| BLOCKED | Cannot be validated until a prerequisite or evidence is available. |
| REVIEW REQUIRED | Requires engineering judgement, independent verification, or project-specific approval. |

Do not convert PARTIAL, BLOCKED, or REVIEW REQUIRED into PASS based only on a successful application startup or unit test.

## 3. Feature inventory and validation register

### A. Workspace, project setup, geometry and CAD

| ID | Feature / repository location | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| A-01 | Workspace overview — `pages/00_Workspace_Overview.py` | Domain navigation and workflow overview | Every navigation destination resolves; descriptions match actual capability; no misleading completion claims | NOT STARTED |
| A-02 | Shared project setup — `pages/3_Project_Setup.py` | Project identification, offshore classification, design references, provenance/review register | Required fields persist across page navigation/reruns; missing basis is flagged; provenance and review state remain traceable | NOT STARTED |
| A-03 | Manual 3D CAD workspace — `pages/0_Main_Structure_Model_Builder.py` | Manual jacket geometry, editing, section/connection assignment | Place/edit/select/delete nodes and members; geometry and properties remain consistent after rerun; undo/redo tested | PARTIAL |
| A-04 | CAD browser interaction | Browser test covers two manually placed nodes, one connecting element and publish | Same manual scenario passes; click coordinates map to intended node/member; no iframe lifecycle errors; published geometry matches CAD | PASS (CI scenario only) |
| A-05 | Shared geometry register — `geometry/geometry_register.py` | Canonical JSON export/import and shared session handoff; round-trip validator added | Node/member IDs, coordinates, connectivity, section/profile, material and model/joint metadata survive export/import; invalid schema or geometry is rejected | PARTIAL |
| A-06 | Geometry builder — `pages/4_Geometry_Builder.py` | Joint coordinates, member connectivity/section and integrity report | Reject duplicate IDs, missing endpoints, invalid dimensions and disconnected/degenerate geometry as applicable; integrity report reproducible | NOT STARTED |
| A-07 | Structural member assignment — `geometry/member_assignment.py` | Per-member assignment and deep-copy isolation implemented; nested mutation regression tests added | Assignment is per member; nested metadata/material changes do not mutate source or other members; unsupported sections are blocked | PARTIAL |
| A-08 | CAD template workflow | Fixed jacket 4/6-leg, portal frame and pipe rack template generation covered by tests; manual/template FEM assembly comparison added for matched portal geometry | Each template generates valid geometry; manual and template models produce equivalent downstream geometry schema and stiffness matrix for identical geometry/properties | PARTIAL |
| A-09 | CAD profile choices: pipe / box / RHS / SHS | UI/catalog coverage must be checked against downstream solver/design applicability | Dimensions and section properties are correct; unsupported analysis/check combinations are explicitly blocked, never silently treated as pipe | NOT STARTED |

### B. Structural properties, connections and loads

| ID | Feature / repository location | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| B-01 | Pipe/material properties and stinger geometry — `pages/5_Pipe_Properties_And_Stinger_Geometry.py` | Circular pipe properties and ideal stinger geometry | Independently hand-check area, inertia, section modulus, mass/weight and geometric outputs; units and invalid dimensions tested | NOT STARTED |
| B-02 | Connection detail and joint design — `pages/6_Connection_Detail_And_Joint_Design.py` | Parametric dimensions, schematic and 3D detail; preliminary calculations | Verify geometry dimensions and force transfer; distinguish geometry output from code capacity; all unsupported modes visibly flagged | PARTIAL |
| B-03 | Bolted connection screening — `engineering_validation/connection_design.py` | Preliminary mechanics screening only; not complete API connection design | Check each implemented failure mode against independent examples; unimplemented bolt limit states explicitly identified | PARTIAL |
| B-04 | Welded connection screening — `engineering_validation/connection_design.py` | Preliminary mechanics screening only; not complete API connection design | Check implemented weld mechanics and units; code factors, weld groups, base metal and other absent modes remain flagged | PARTIAL |
| B-05 | Tubular joint geometry / solid / mesh | Geometry and mesh utilities/tests exist; not API joint capacity | Validate dimensions, connectivity, mesh convergence and geometric sanity; do not report capacity until Section 14 checks exist | PARTIAL |
| B-06 | Dead/live/wind/wave/Morison/seismic load inputs — `geometry/fem_load_cases.py` | Preliminary load generation, not full project load derivation | Validate units, axes, direction, tributary/drag assumptions, water depth, wave kinematics, current and load provenance against independent hand calculations | PARTIAL |
| B-07 | Boundary conditions and nodal loads — `pages/7_FEM_Structural_Analysis_Foundation.py` | Support restraints and nodal load input | Verify restrained/free DOFs, sign convention, duplicate loads, load persistence and reaction equilibrium | NOT STARTED |
| B-08 | Member distributed/fixed-end loads | Specialized load assembly modules/tests exist | Independent member-load vector and equilibrium checks; verify local/global transformation and end-action signs | PARTIAL |

### C. FEM and structural response

| ID | Feature / repository location | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| C-01 | 3D frame FEM — `geometry/fem_frame.py` | First-order linear elastic Euler-Bernoulli frame formulation | Analytical cantilever, portal frame and 3D benchmarks; stiffness symmetry, stability, units and convergence checked | PARTIAL |
| C-02 | FEM load cases and response — `pages/8_FEM_Load_Cases_And_Structural_Response.py` | Static cases and response summaries/plots | Verify displacement, reactions, member end actions, local axes and equilibrium against independent reference cases | NOT STARTED |
| C-03 | Force diagrams and stress recovery | Spanwise force diagrams, beam-section stress and 3D response visuals exist | Numerical values match recovered section actions; plot labels/units and envelope locations are correct | NOT STARTED |
| C-04 | Deformed shape and animation | Visualization feature exists | Deformation scale is disclosed; undeformed/deformed coordinates match solver output; animation does not imply nonlinear response | NOT STARTED |
| C-05 | User-defined linear combinations | UI and linear combination workflow exist | Verify signed superposition, missing/duplicate case handling and result metadata | NOT STARTED |
| C-06 | Global equilibrium and solver diagnostics — `geometry/fem_validation.py` | Equilibrium/benchmark tools exist | Force and moment residuals within stated numerical tolerance for independent cases; failure is visible and traceable | PARTIAL |
| C-07 | Mesh refinement and station recovery — `pages/9_FEM_Validation_And_Design_Checks.py` | Refinement/recovery workflow surfaced | Demonstrate convergence of selected response quantities and preserve original model/results | NOT STARTED |
| C-08 | Advanced stress / interaction screening | General mechanics diagnostics exist; not a complete code check | Verify stress components and sign/units; clearly separate elastic screening from code resistance checks | PARTIAL |
| C-09 | FEM report exports — `geometry/fem_report_exports.py` | Export utilities exist | Exported report matches on-screen inputs/results, includes units, assumptions, model identity, load cases, date and review status | NOT STARTED |

### D. API RP 2A-LRFD design checks

| ID | Feature / clause | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| D-01 | Design basis and applicability, Sections 1–7 | Partial project design basis register | Capture structure type, exposure, design situations, service life, jurisdiction, edition and assumptions; reject incomplete basis | PARTIAL |
| D-02 | Pre-service loads, Section 8 | Not established as complete | Separate fabrication, lifting, loadout, transportation, installation and removal cases with traceable derivation | NOT IMPLEMENTED |
| D-03 | In-place load combinations, Sections 9.9–9.10 | L-1 factor engine and compatible first-order linear-static FEM superposition exist | Verify every factor and equation against supplied edition; validate action mapping and signed effects; Do/De independently derived; L-2/L-3 blocked | PARTIAL |
| D-04 | ALS and seismic, Sections 10–11 | Partial seismic/diagnostic capabilities; complete API procedures absent | Validate applicable ALS/seismic definitions, factors, ductility/RSR and acceptance criteria | NOT IMPLEMENTED |
| D-05 | Global structural analysis, Section 12 | First-order linear elastic 3D frame FEM foundation | Confirm idealization, rigid links/offsets, local axes, boundary conditions, second-order/nonlinear and dynamic applicability | PARTIAL |
| D-06 | Tubular axial tension, Section 13.2.2 | Initial equations 13.2-1/13.2-2, γR,t=1.05 | Independent analytical checks, unit/sign/envelope checks, applicability and resistance factor verified | PARTIAL |
| D-07 | Tubular axial compression and buckling, Section 13.2.3 | Initial equations 13.2-3 through 13.2-10; γR,c=1.18; explicit K/L; limits t≥6 mm, D/t≤120; hydrostatic compression blocked | Independently verify both axes, low/high slenderness branches, local buckling and controlling-axis sensitivity | PARTIAL |
| D-08 | Tubular bending, shear, torsion, hydrostatic and combined actions, Sections 13.2 onward | Not fully implemented as API checks | Implement clause-by-clause with applicability, factors and independent benchmarks | NOT IMPLEMENTED |
| D-09 | Tubular joint resistance, Section 14 | No complete API joint capacity implementation | Implement joint classification, geometry limits, chord/brace interaction, simple/overlap and special joint cases | NOT IMPLEMENTED |
| D-10 | Mechanical/grouted connections, Section 15 | Preliminary generic connection screening only | Implement applicable API provisions separately; do not relabel generic bolt/weld screening | NOT IMPLEMENTED |
| D-11 | Fatigue, Section 16 | No complete fatigue assessment | Validate wave scatter, stress ranges, SCFs, S-N curves, damage accumulation, DFF and inspection assumptions | NOT IMPLEMENTED |
| D-12 | Foundations, Section 17 | Separate soil/foundation utilities may exist; API completeness not established | Verify geotechnical basis, pile axial/lateral capacity, group effects, wall thickness and shallow foundation applicability | REVIEW REQUIRED |
| D-13 | Corrosion/materials, Sections 18–19 | Material catalog/basic properties | Validate corrosion zones/allowance, strength groups, toughness, temperature, specifications and material certificates | PARTIAL |
| D-14 | Welding/fabrication/QA-QC, Sections 20–21 and Annex E | Detail utilities only | Validate WPS, inspection, tolerances, fabrication QA/QC and records | NOT IMPLEMENTED |
| D-15 | Loadout/transport/installation/reuse, Sections 22–23 | Separate engineering workspaces, not complete API workflows | Validate construction-stage load cases, analysis, acceptance and reuse/in-service integrity | NOT IMPLEMENTED |

### E. Offshore installation, pipelay and onshore domains

| ID | Feature / repository location | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| E-01 | Offshore structural benchmarks — `pages/1_Offshore_Structural_Benchmarks.py` | Jacket Morison and jack-up spectral benchmark workflows | Reproduce documented reference outputs; validate input provenance, assumptions and sensitivity | NOT STARTED |
| E-02 | Quacking Dolphin pipelay assistant — `pages/2_Quacking_Dolphin_Pipelay_Assistant.py` | Existing pipelay assistant interface/tools | Verify each tool schema, input validation, calculation result and guardrails; distinguish informational AI output from solver result | NOT STARTED |
| E-03 | Offshore installation engineering hub — `pages/10_Offshore_Installation_Engineering_Hub.py` | Integration workspace/inventory, not all original engines integrated | Each linked engine opens and has declared input/output and validation status | PARTIAL |
| E-04 | Onshore pipe rack — `pages/11_Onshore_Pipe_Rack_Engineering.py` | Project definition and shared module links; load register not established | Validate project definition, load cases, geometry, FEM and code design before claiming design workflow | PARTIAL |
| E-05 | Robotic S-lay / J-lay / optimization — `pages/12_Robotic_Pipelay_And_Optimization.py` | S-lay v8a workflow, v8b stinger proposal, project GA; J-lay coverage not established | Reproduce original v8a baseline; verify dynamic time recovery; v8b remains blocked until coupled action/reaction evidence; J-lay must be independently implemented/verified | PARTIAL |
| E-06 | Static pipelay / catenary / wave dispersion / vessel and seabed diagnostics | Specialized engineering modules and tests exist | Verify governing equations, boundary conditions, conservation/equilibrium and independent benchmark cases | PARTIAL |

### F. Reporting, audit and platform governance

| ID | Feature | Current implementation assessment | Validation acceptance criteria | Initial status |
|---|---|---|---|---|
| F-01 | Traceability register and standards registry | Registry and clause traceability UI exist | Every active check maps to exact edition/clause/equation, inputs, units, assumptions, factors and tests | NOT STARTED |
| F-02 | Review status and engineering guardrails | REVIEW REQUIRED and partial implementation guardrails present | Unsupported/out-of-range conditions block or warn; no silent fallback or false approval | PARTIAL |
| F-03 | Calculation report and downloadable evidence | Export surfaces exist | Report reconciles exactly to calculation record and preserves provenance/limitations | NOT STARTED |
| F-04 | Audit trail / reproducibility | Audit-oriented modules/tests exist; end-to-end governance validation pending | Record model/version, input provenance, run identity, output, reviewer and changes | NOT STARTED |
| F-05 | UI accessibility and contrast | Marine-blue navigation and sunset-orange canvas styling implemented | Audit every page, widget, disabled state, plot, table, modal and sidebar at desktop/mobile widths | NOT STARTED |
| F-06 | Deployment / Streamlit runtime | CI startup smoke passes; production deployment not certified by CI | Open deployed URL, navigate all pages, run representative workflow and confirm deployed commit/configuration | BLOCKED |

## 4. Existing automated test inventory

The repository currently contains automated test files covering:
- CAD workspace, main structure model, manual CAD handoff and browser interaction.
- Geometry register, member assignment and jacket model integration.
- FEM frame, load cases, equilibrium residual diagnostics, advanced stress and FEM stage workflow.
- API RP 2A-LRFD load combinations, FEM integration, tubular axial checks and independent analytical benchmarks.
- Connection design, connection geometry, tubular joint solids/mesh and member mesh.
- Wave dispersion/input consistency, pipelay catenary/sagbend, static hand checks, robotic pipelay adapters and guardrails.
- Jacket, jack-up, monopod and fixed-leg reference/diagnostic suites.
- Project setup, deployment source contracts, standards registry and audit tools.

Test-file presence does not establish that every UI path or engineering case has been validated. The test-to-feature mapping and uncovered requirements must be expanded during execution.

## 5. Validation execution protocol

For each ID:
1. Record exact branch and commit SHA.
2. Record test case ID, preconditions, model identity and input dataset.
3. Record expected result and independent reference/calculation where applicable.
4. Execute automated test and, where UI is involved, browser/manual interaction.
5. Record actual result, tolerance, units, screenshots/logs or exported report reference.
6. Record defect, severity, owner and corrective commit if failed.
7. Retest the original failure case and run regression suite.
8. Assign PASS only when acceptance criteria are satisfied; otherwise retain PARTIAL, FAIL, BLOCKED, NOT IMPLEMENTED or REVIEW REQUIRED.

### Required evidence record template

| Field | Value |
|---|---|
| Feature ID | |
| Branch / commit SHA | |
| Test case ID | |
| Model / input dataset | |
| Preconditions | |
| Expected result / reference | |
| Actual result | |
| Error / tolerance / units | |
| Evidence URL or artifact | |
| Result status | |
| Defect / corrective commit | |
| Reviewer / review date | |

## 6. First validation campaign — execution order

1. **Campaign A:** A-02 through A-09 — project setup, geometry integrity, manual/template CAD, member assignment, profile/material data and shared geometry handoff.
2. **Campaign B:** B-01, B-06 through B-08 — section properties, load input, support restraints, nodal/member loads.
3. **Campaign C:** C-01 through C-09 — FEM analytical benchmarks, equilibrium, response recovery, refinement and report reconciliation.
4. **Campaign D:** D-03, D-06 and D-07 — currently implemented API LRFD combination and Section 13.2 axial checks; test supported range and blocked cases.
5. **Campaign E:** remaining connection, installation, pipelay, onshore and governance features; mark missing capability explicitly.

**Release gate:** no overall PASS or API-compliant claim while applicable clauses, load cases, limit states, independent verification or qualified review remain incomplete.

**Current overall status: PARTIAL IMPLEMENTATION — REVIEW REQUIRED.**


## 7. Campaign A execution update — 2026-12-17

**Validated branch:** `audit/engineering-hardening`  
**Validated commit:** `bffb4497825c2e03be9319bb1f2558f2d84d58e1`  
**CI evidence:** [GitHub Actions run 49816931903](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49816931903) — all four jobs completed successfully.

| Feature ID | Updated status | Evidence / limitation |
|---|---|---|
| A-03 | PARTIAL | Revision-based Streamlit data-editor keys were added so canonical CAD changes (manual node/element creation, deletion, template/grid generation and undo/redo restore) force fresh editor state. The manual browser scenario passes, but broader per-member editing, delete/undo/redo and persistence coverage remains open. |
| A-04 | PASS (scenario-scoped) | Browser CI confirms two manually placed nodes, one connecting element and publish to the shared geometry register. This PASS applies only to that scenario, not all CAD interactions. |
| A-06 | PARTIAL | Geometry validation now rejects distinct joint IDs at coincident coordinates within 1e-9 m; regression test added. Other geometry integrity cases and round-trip validation remain open. |
| A-08 | PARTIAL | Template dimension validation now rejects non-finite/non-positive dimensions and invalid bay counts (including boolean and non-integer values). Full template-family coverage and geometry handoff checks remain open. |

**Defects addressed in this campaign**
- Stale `st.data_editor` widget state could overwrite canonical member assignment data after CAD geometry changed. Revision-based editor keys address the stale-state path; the manual browser publish regression now passes.
- Distinct joint IDs could represent coincident XYZ coordinates. A 1e-9 m tolerance check and regression test now reject this condition.
- Template dimensions could previously admit NaN/infinity, and bay count could accept invalid types. Finite positive dimensions and positive integer bay-count validation were added.

**Next acceptance work**
1. Expand template tests across every available template family and verify unique IDs, valid connectivity, non-coincident joints and successful geometry-register validation.
2. Test assignment isolation: editing one member's profile/material must not mutate another member.
3. Test publish/reload round-trip preservation of IDs, coordinates, connectivity, profile, material and source metadata.
4. Expand browser scenarios for select/inspect, edit, delete, undo/redo and publish after each operation.

This update does not certify the entire CAD workspace, does not establish production deployment, and does not change the overall status: **PARTIAL IMPLEMENTATION — REVIEW REQUIRED**.


## 8. Campaign A2 — geometry persistence, assignment isolation and FEM handoff

**Branch:** `audit/engineering-hardening`  
**Latest implementation commit:** `1010d0bfa1dfe8e97fabe5d578442c3cd70867bf`  
**CI status:** [Engineering validation guardrails run 49912952578](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49912952578) has been created and its four jobs were still QUEUED at the latest check. The tests below are added but are **not yet reported as passing**.

| Workstream | Implementation added | Regression evidence added | Current status |
|---|---|---|---|
| Geometry round-trip | Strict canonical JSON serializer/deserializer; schema-version gate; revalidation of geometry and member assignments; joint metadata preserved by legacy geometry adapter; model-level metadata retained; Streamlit JSON import control loads the restored model into shared session state | Export/import equality checks for joint IDs, coordinates, connectivity, profile/material data, joint metadata and model metadata; invalid geometry and unsupported schema rejection | PARTIAL — CI pending |
| Assignment isolation | Deep-copy behavior for assignment enrichment and single-member updates, including nested values | Tests mutate nested metadata/material values after update/enrichment and assert source/other members remain unchanged | PARTIAL — CI pending |
| CAD-to-FEM handoff | Canonical handoff shared by manual CAD and template data; FEM assembly consumes canonical joints, members and profile catalog | Matched portal-frame geometry rebuilt through manual add-node/connect-node operations; compare node map, member ordering and global stiffness matrix against template handoff | PARTIAL — CI pending |

**Implementation notes**
- `serialize_canonical_model` emits strict JSON and normalizes non-finite optional numeric values to JSON null; imported geometry is still validated and invalid coordinates/dimensions are rejected.
- `deserialize_canonical_model` currently accepts schema version `2.1` only. Future schema migrations require an explicit migration path.
- The UI import path restores the canonical model to the current Streamlit session; this is not a server-side durable project database or multi-user persistence layer.
- The matched FEM test compares assembled stiffness matrices for identical geometry, profile and material inputs. It does not prove all manually created or template-generated structures are stable, adequately restrained, or design compliant.
- Connection labels remain metadata in the current rigid-ended FEM foundation; this test does not model bolt/weld stiffness or connection flexibility.

**Next acceptance work**
1. Obtain a successful CI run for the latest commit and inspect any failures before updating statuses.
2. Add browser-level upload/export/re-import test to prove the Streamlit import workflow works end-to-end.
3. Add a matched geometry handoff test using a fixed jacket template and a manually recreated jacket—not only a portal frame.
4. Verify post-import editing and republishing preserve model metadata and do not leave stale FEM results active.
5. Keep A-05, A-07 and A-08 at PARTIAL until all applicable acceptance criteria and CI evidence are satisfied.

Overall status remains **PARTIAL IMPLEMENTATION — REVIEW REQUIRED**. No changes were merged to `main`.


## 9. Campaign A3 — browser round-trip, fixed-jacket equivalence and stale-result control

**Implementation commit set:** canonical signature/invalidation helper, CAD/FEM page guards, fixed-jacket and republish regressions, expanded Chromium browser scenario.  
**Validation state:** PASS for the explicitly listed regression scenarios on commit `f9c5e4728b85edd0c126dade1114a24f9ed98ee2`; this does not close the broader CAD feature inventory.

| Acceptance item | Test implementation | Required evidence | Status |
|---|---|---|---|
| Browser export → import → read-back | `tests/browser/test_manual_cad_browser.py` downloads canonical JSON, checks record type/IDs/counts, uploads the same file, imports it, reads back model identity/counts and republishes | Chromium run 49918339759 completed the full sequence successfully | PASS (scenario-scoped) |
| Fixed Jacket 4-leg equivalence | `tests/test_cad_workspace.py` reconstructs template nodes/members through manual CAD operations and compares FEM node identity, element order and global stiffness | Unit tests passed in CI run 49918339759 | PASS (assembly equivalence only) |
| Fixed Jacket 6-leg equivalence | Same test path for six-leg geometry | Unit tests passed in CI run 49918339759 | PASS (assembly equivalence only) |
| FEM result invalidation | `invalidate_stale_fem_results` compares solved and current canonical signatures; CAD draft divergence and FEM page signature checks clear stale solved output and dependent combinations/member checks | Unit regression and full CI run 49918339759 passed; stale artifacts are asserted absent after model change | PASS (session-state regression + page integration) |
| Republish after geometry and assignment edit | Regression mutates a joint coordinate and member orientation assignment, republishes, and verifies the new canonical signature and values | Unit regression and browser import/republish scenario passed in CI run 49918339759 | PASS (scenario-scoped) |

**Known scope limits:** these comparisons verify geometry handoff and linear-elastic FEM assembly equivalence for identical input models. They do not validate jacket boundary conditions, hydrodynamic loading, pile-soil interaction, code resistance, joint capacity, fatigue, or design adequacy. Canonical import remains session-scoped, not durable project-database persistence.

**Previous CI finding:** run [49912952578](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49912952578) completed unit tests, OpenSCAD reference and Streamlit startup successfully, but the manual CAD browser job failed because the publish control was still disabled at the assertion point. The browser test now waits for the enabled state and extends through export/import/read-back/republish; the new run is required to determine whether this resolves the failure.


**Latest browser import correction and regression run:** the failed browser trace showed the test was selecting the first generic file input and the import button consequently remained disabled. The test now targets the Streamlit `stFileUploader` container explicitly and supplies the exported bytes with an explicit `canonical-roundtrip.json` filename and `application/json` MIME type. Follow-up run: [49915838694](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49915838694) — pending at register update.

**Stale-output hardening:** invalidation now clears solved FEM artifacts and dependent user/API combination/member-check outputs (`s5_combo`, `s5_api_combo`, `s5_api_member_check`) when the canonical fingerprint changes. Regression asserts each is removed. Unit tests and full CI must pass before this control is marked validated.


**Campaign A3 CI closure — 2026-12-17**

- Commit: `f9c5e4728b85edd0c126dade1114a24f9ed98ee2`
- Workflow: [Engineering validation guardrails run 49918339759](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49918339759)
- Result: **4/4 jobs PASS** — unit tests, Streamlit startup smoke, OpenSCAD CAD reference, and manual CAD browser.
- The Chromium browser test completed manual node/element creation, publication, canonical JSON export, upload to the canonical uploader with explicit filename/MIME type, import validation, read-back of node/member identity/counts, and republish.
- The unit suite passed the fixed-jacket 4-leg/6-leg manual-vs-template FEM assembly equivalence checks and stale-result invalidation checks. Invalidation removes solved FEM state, assembly, signature, ordinary combination, API RP 2A combination, and API member-check artifacts when the canonical model fingerprint changes.
- A test diagnostic was added so future import regressions report whether import was explicitly blocked or neither success nor error was rendered, including page text and browser diagnostics.

**Campaign A3 acceptance disposition:** all five listed scenarios are PASS within their stated test scope. A-05 remains PARTIAL because durable project persistence and full assignment-field browser round-trip are not established. A-03 and A-08 remain PARTIAL because broad editing/template-family coverage is incomplete. Overall platform status remains **PARTIAL IMPLEMENTATION — REVIEW REQUIRED**. No merge to `main` was performed.

## 10. Campaign B — load generation and FEM benchmark expansion (in progress)

**Scope:** independent internal benchmarks for section properties, load resultants, global equilibrium, mesh convergence, and load-input robustness. These are software verification tests, not third-party engineering verification or a declaration of code compliance.

**Recent verified CI baseline before the latest benchmark additions:** runs [49928120194](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49928120194) and [49928186316](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49928186316) completed 4/4 jobs, including unit tests, manual CAD browser, OpenSCAD reference, and Streamlit startup smoke.

**Latest benchmark commits (CI evidence not yet available for these commits):**
- `b1807341d1f9710bf7e400ff6c40d3b16251e946`: adds an independent DEAD self-weight resultant/support-reaction check and an SEISMIC equivalent-static lumped-mass force and first-moment check.
- `e74330178b121698dd5881bd324eb8d0e47fa439`: adds a wave-only Morison benchmark comparing production consistent-load resultant against 160-point independent Gauss-Legendre integration of linear Airy wave kinematics and Morison drag/inertia.

| Benchmark | Evidence added | Status |
|---|---|---|
| Pipe and RHS section properties | Independent closed-form area, inertia and thin-wall Bredt torsion comparisons | PASS (internal CI run 49920545447) |
| Cantilever uniform distributed load | Closed-form support reactions and tip deflection | PASS (internal CI run 49921267962) |
| Portal frame equilibrium | Independent global force and moment resultants for point and distributed loads | PASS (internal CI runs 49922009724 and 49924479802) |
| Mesh refinement | 1/2/4/8 segment convergence to independent cantilever closed-form displacement | PASS (internal CI run 49925904508) |
| Wind/wave input validation and restraints | Non-finite parameter rejection, Boolean restraints, unstable rigid torsion mode, local axes and section-roll regressions | PASS within test scope (internal CI runs 49926664664 and 49928120194) |
| Morison steady-current drag | Independent constant-drag line-load resultant and consistent end actions | PASS (internal CI run 49928186316) |
| DEAD self-weight independent resultant | `rho A g L`, support reaction and equilibrium moment | REVIEW REQUIRED — latest commit has no recorded CI result |
| SEISMIC lumped mass | Independent `m a`, nodal half-mass forces and first moment | REVIEW REQUIRED — latest commit has no recorded CI result |
| Wave-only Morison Airy integration | Independent high-order numerical integration of wave drag and inertia | REVIEW REQUIRED — latest commit has no recorded CI result |

**Limitations retained:** wave model is linear regular Airy wave theory with Morison loading and simplified member projected diameter; it does not establish applicability for breaking waves, irregular seas, marine growth, shielding, diffraction, slamming, current profiles, hydrodynamic coefficients, or full offshore environmental load derivation. DEAD and SEISMIC models likewise use explicit simplified assumptions; added mass, equipment/marine growth mass, modal/dynamic seismic analysis, and project-specific mass participation are not established by these tests.

**Campaign B continuation — 2026-12-17**

- Seismic benchmark reference correction: [run 49940454192](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49940454192) completed all four jobs successfully. The independent first-moment check is now taken about restrained support A, with the correct 5 m lever arm.
- Wind projection benchmarks: [run 49940503591](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49940503591) completed all four jobs successfully. Tests cover oblique wind projection normal to the member axis and zero transverse load for wind parallel to the member axis.
- Browser workflow extension: `tests/browser/test_manual_cad_browser.py` now continues from a manually created/published CAD model into the FEM page, applies six base restraints, creates an equivalent-static seismic case, and requests a solve. Runs [49941270827](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49941270827) and [49941303164](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49941303164) were still in progress at the latest check; browser acceptance is not yet PASS.
- Nodal point-load equilibrium: `tests/test_fem_load_cases.py` adds a cantilever regression comparing the support reaction, independently calculated global force/moment balance, and transformed recovered member-end action. Commit `c47445f9ad9a482675e651838873db964a0b13e0`; [run 49941392723](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49941392723) was queued/in progress at the latest check.
- Manual nodal-load entry is not exposed in the current FEM UI. The browser scenario validates seismic-generated nodal loads, not a general-purpose six-component nodal-load editor.

| Additional benchmark / workflow | Evidence | Status |
|---|---|---|
| Seismic independent first-moment reference correction | CI run 49940454192, 4/4 jobs | PASS (test scope) |
| Wind oblique and parallel member-axis projection | CI run 49940503591, 4/4 jobs | PASS (test scope) |
| FEM restraints + equivalent-static seismic browser workflow | Runs 49941270827 and 49941303164 | REVIEW REQUIRED — browser jobs pending |
| Nodal point-load reaction/member-end-action/global equilibrium | Commit c47445f9; CI run 49941392723 | REVIEW REQUIRED — CI pending |

Campaign B remains open. B-06 and B-08 remain PARTIAL; B-07 remains NOT STARTED until the boundary-condition and nodal-load workflows meet their acceptance criteria. Overall status remains **PARTIAL IMPLEMENTATION — REVIEW REQUIRED**.


## 11. Campaign B2 — spanwise member actions and Morison partial-submergence regression

**Validation branch:** `audit/engineering-hardening`  
**Latest verified implementation commit:** `57adf736b39b70b6d2a839129af884f8ae87bd21`  
**CI evidence:** [Engineering validation guardrails run 50051079346](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50051079346) — **4/4 jobs PASS** (unit tests, OpenSCAD CAD reference, manual CAD browser, Streamlit startup smoke).

### Defect and correction

A duplicate set of top-level functions in `engineering_validation/geometry/fem_load_cases.py` shadowed the newer load-generation implementation. The duplicate block was removed in commit `c3faf3bf3ca95894873633c5a72a3e707b7aeb54`. An AST regression test was added in `3e32f8a12d79368e361ff362f35d5386eee1b2c3` to reject duplicate top-level function definitions in that module. CI run [50048592944](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50048592944) and guardrail run [50048697702](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50048697702) both completed successfully.

### Evidence and scope

| Benchmark / control | Evidence | Status |
|---|---|---|
| Piecewise ramp/plateau/ramp-down distributed-load recovery | Independent cut shear/moment integration with knots not aligned to recovery stations; CI run 49963566801 | PASS (defined load profile and test scope) |
| Differential consistency of spanwise internal actions | Independent finite-difference checks for axial force, both shears and both bending moments; CI run 49964301811 | PASS (defined sign convention and test scope) |
| Combined regular Airy wave + steady current, fully submerged member | Independent vector quadrature comparison of Morison drag/inertia and consistent element actions; CI run 49986643590 | PASS (tested fully submerged configuration) |
| Combined regular Airy wave + steady current, partially submerged vertical member | Production distributed-load samples and consistent actions compared with independent high-order quadrature; shadowed implementation removed; CI run 50048592944 | PASS (tested vertical member crossing SWL, specified water depth and test wave/current inputs) |
| Quadrature reduction after explicit breakpoint splitting | Reduced Gauss-Legendre integration from 192 to 12 points per smooth interval; full CI run 50051079346 | PASS (regression suite and tested partial-submergence benchmark) |
| Duplicate top-level FEM load-function guard | AST test in CI run 50048697702 | PASS (target module only) |

The quadrature rule is applied after splitting integration intervals at known free-surface and seabed breakpoints. This is intended to resolve the discontinuity by interval partitioning and integrate the smooth portions with a lower-order rule. The CI result supports the tested case; it does not establish a universal error bound for all member orientations, wave periods/heights, current profiles, diameters, water depths or wet/dry transition arrangements.

### Limitations and next acceptance work

- Current evidence covers regular linear Airy wave kinematics with the implemented Morison drag/inertia model and the explicit test configurations. It does not validate irregular waves, breaking waves, diffraction, slamming, marine growth, shielding, complex current profiles or project-specific hydrodynamic coefficients.
- Extend independent partial-submergence benchmarks to inclined and horizontal members, both SWL and seabed crossings, members fully above water and fully below seabed, and multiple wet/dry intervals where supported.
- Add parameter sweeps for wave period, wave height, current speed, diameter, depth and member orientation; establish tolerances against independent quadrature convergence rather than relying on a single passing configuration.
- Verify cut-section equilibrium and recovered spanwise actions for partially submerged members, including station locations immediately on either side of each wet/dry breakpoint.
- Record performance comparisons on representative multi-member models before claiming a material application-level speedup.

**Disposition:** B-06 and B-08 remain **PARTIAL**. The named regression scenarios are PASS within their explicit test scope. The platform remains **PARTIAL IMPLEMENTATION — REVIEW REQUIRED**; no API compliance, independent engineering certification or production deployment claim is made. No merge to `main` was performed.


## 12. Campaign B3 — Morison dry limits, inclined-member parameter sweep and consistent-load interpolation correction

**Validation branch:** `audit/engineering-hardening`  
**Implementation commits:** `e78b5a5411d0a0a4942f9fb6bb66537b3e0ac5c4` (local-Z Hermite interpolation correction), `7687b4aa852c36df7394ecbfb9eaf5dd66178291` (independent reference and local-axis test corrections).  
**CI evidence:** [Engineering validation guardrails run 50053749841](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50053749841) — **4/4 jobs PASS**, including **530 unit tests**, OpenSCAD CAD reference, manual CAD browser, and Streamlit startup smoke.

### Correction found during independent validation

The independent Morison wrench comparison exposed a sign inconsistency in the local-Z Hermite interpolation row used by `_consistent_local_load`. The final rotational shape-function term for local-Z displacement/local-Y rotation was changed from `L*(r**3-r**2)` to `L*(r**2-r**3)`, consistent with the local-y/local-z bending sign convention in the element stiffness formulation. The independent test reference was updated to the corresponding Hermite row. This correction changes the consistent nodal moment distribution for loads acting in the local-z direction; it is not merely a test tolerance adjustment.

### Evidence and scope

| Benchmark / control | Evidence | Status |
|---|---|---|
| Horizontal member fully submerged / fully dry limiting cases | Horizontal member uses a non-parallel local-y reference; wet case produces nonzero Morison load, dry case produces zero distributed and consistent nodal actions | PASS (limiting configurations) |
| Member fully above SWL and fully below seabed | Both dry-domain limits assert zero distributed load and zero 12-component consistent element action | PASS (tested elevations) |
| Inclined member crossing seabed and SWL | Three scenarios vary water depth, wave height, period, steady current, diameter and inclination | PASS (three defined scenarios) |
| Independent global force and moment wrench | 256-point Gauss-Legendre integration over the analytically submerged interval compared with transformed consistent local end actions and their global moments | PASS (specified scenarios and tolerances) |
| Local-Z Hermite interpolation sign correction | Independent reference shape function and full unit suite; CI run 50053749841 | PASS (tested interpolation/load cases) |
| Full guardrail regression | CI run 50053749841, 4/4 jobs | PASS |

### Interpretation and remaining limits

- The 256-point reference is an independent numerical quadrature of the implemented regular linear Airy + Morison equations, not independent validation of those physical equations or their applicability.
- The parameter sweep covers three deliberately selected inclined members. It is not a statistically or physically comprehensive design envelope.
- Horizontal-member tests cover fully submerged and fully dry limits; a horizontal member cannot cross a horizontal SWL/seabed plane along its centerline unless its geometry or water level varies along the span.
- The tests compare total global force and moment wrench. They do not yet establish cut-section equilibrium at stations immediately on both sides of each wet/dry breakpoint, nor validate the spanwise internal-force recovery for these partial-submergence cases.
- The local-Z interpolation correction warrants continued regression of transverse loads in both local directions, including uniform, triangular and piecewise profiles, and comparison of recovered end actions with closed-form beam solutions.

**Next acceptance work**
1. Add cut-section force/moment balance at stations below, at, and above both seabed and SWL crossing coordinates; compare with independent integration of the distributed Morison load over each cut segment.
2. Extend parameter coverage to both transverse local directions and members with nonzero out-of-plane orientation; retain independent quadrature convergence checks.
3. Add regression cases for local-Z distributed loads using uniform, triangular and piecewise profiles, comparing both nodal actions and recovered member-end actions.
4. Keep B-06/B-08 PARTIAL until the cut-section and wider orientation acceptance criteria are completed.

**Disposition:** the named dry-limit, three-scenario inclined-member wrench, interpolation and CI checks are PASS within their explicit scope. B-06 and B-08 remain **PARTIAL**. All engineering results remain **REVIEW REQUIRED**. No API compliance, independent engineering certification or production deployment claim is made. No merge to `main` was performed.

## 13. Campaign B4 — sampled Morison cut-section balance and local-Z load recovery

**Validation branch:** `audit/engineering-hardening`  
**Latest tested implementation commit:** `e8b108c1e9fbb1725bd0f45830524f15be57f82a`  
**CI evidence:** [Engineering validation guardrails run 50057847986](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50057847986) — **4/4 jobs PASS**, including **532 unit tests (1 skipped)**, manual CAD browser, OpenSCAD CAD reference, and Streamlit startup smoke.

### Evidence added

| Benchmark / control | Evidence | Status |
|---|---|---|
| Morison wet/dry breakpoint-aware recovery samples | Recovery sample set retains the 81-point baseline plus one-sided samples at each known SWL/seabed crossing (`crossing ± 1e-9`) and the exact crossing; regression asserts the breakpoint samples and wet/dry load behavior; CI run 50054519238 | PASS (sample construction and tested inclined-member cases) |
| Morison cut-section force/moment balance | Cut-section reference integrates the stored piecewise-linear sampled load field, splitting at each sample knot, and compares recovered actions at selected stations; the continuous Morison field is assessed separately by global-wrench quadrature; CI run 50057847986 | PASS (sampled-load representation and tested stations) |
| Local-Z uniform distributed load | Independent 12-point Gauss integration of the sampled piecewise-linear load representation checks local-Z shear and bending moment, including free-end limits | PASS (defined cantilever case) |
| Local-Z triangular distributed load | Same independent cut integration and end-action checks for a triangular profile | PASS (defined cantilever case) |
| Local-Z piecewise ramp/plateau/ramp profile | Same independent cut integration for a piecewise profile; verifies other force components remain zero | PASS (defined profile and test stations) |
| Full guardrail regression | CI run 50057847986, 4/4 jobs; 532 tests, 1 skipped | PASS |

### Interpretation and limitations

- The cut-section benchmark deliberately checks equilibrium against the **same sampled piecewise-linear load representation consumed by the recovery algorithm**. It does not claim that this interpolation is identical to the continuous nonlinear Morison distribution between samples.
- Continuous Morison loading and its total global force/moment wrench remain a separate numerical-integration check. That quadrature uses the implemented regular Airy-wave/Morison equations; it is not independent physical validation of those equations or their offshore applicability.
- The one-sided `1e-9` normalized-span offsets preserve numerical samples immediately around known crossings; they do not represent an exact mathematical discontinuity or establish a universal interpolation-error bound.
- The local-Z tests cover the named uniform, triangular and piecewise cantilever profiles. Broader member orientations, arbitrary cut locations, multi-span structures and convergence of recovery sample density remain open.
- The successful browser, OpenSCAD and startup jobs are regression evidence for those software paths; they do not expand the engineering acceptance scope of the Morison or local-Z benchmarks.

### Next acceptance work

1. Add arbitrary cut stations on both sides of every wet/dry crossing and verify force/moment balance with the sampled load field.
2. Extend local-Z differential checks to multiple member orientations and nonzero out-of-plane geometry; include local-Y/local-Z coupled and transformed global-action checks.
3. Perform bounded sample-density sensitivity (e.g. 81/161/321/641 points) against continuous-field quadrature for representative wave/current cases; define explicit acceptance tolerances before choosing a production density.
4. Keep B-06 and B-08 **PARTIAL** until the broader orientation, arbitrary-station and sample-convergence criteria are satisfied.

**Disposition:** the named sampled-load cut-section and local-Z profile regressions are PASS within their defined scope. B-06 and B-08 remain **PARTIAL**. All engineering results remain **REVIEW REQUIRED**. No API compliance, independent engineering certification or production deployment claim is made. No merge to `main` was performed.


## 14. Campaign C1 — four-leg tapered jacket template

**Validation branch:** `audit/engineering-hardening`  
**Implementation and test commit:** [`5a3242e533c64e894a3020f376b54af51bc1a741`](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/commit/5a3242e533c64e894a3020f376b54af51bc1a741)  
**CI evidence:** [Engineering validation guardrails run 50165686340](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50165686340) — **4/4 jobs PASS**.

### Scope and implementation

- Added a selectable `Fixed jacket (4-leg, tapered)` option to Structure Model Builder → Template structure; existing 4-leg, 6-leg, portal-frame and pipe-rack options are retained.
- Added separate top-level leg spacing inputs in X and Y. Bottom spacing continues to use the existing Bay spacing X/Y inputs.
- The top and bottom footprints are centered relative to the same jacket center; leg coordinates transition linearly with elevation between the bottom and top dimensions.
- The template produces the same canonical joint/member records as other templates; it does not create a separate FEM model format.
- This is a geometric centerline taper. It does not generate tubular saddle/bevel solids, connection detailing, or fabrication geometry.

### Evidence

| Check | Evidence | Status |
|---|---|---|
| Distinct top and bottom footprint | Unit test uses bottom 12 m × 10 m and top 8 m × 6 m; verifies all four dimensions and intermediate linear coordinates | PASS |
| Geometry integrity | Same test validates generated joints/members and unique member IDs | PASS (tested 3-bay four-leg configuration) |
| Invalid top dimensions | Unit test rejects zero, negative and non-finite top dimensions | PASS |
| Unit regression | CI run 50165686340: 536 tests, 1 skipped | PASS |
| Manual CAD browser regression | CI run 50165686340: `test_place_two_nodes_connect_element_and_publish` passed | PASS (existing manual CAD workflow; not a direct browser test of the new template selector) |
| OpenSCAD reference | CI run 50165686340: independent tubular-joint Boolean reference test passed | PASS (existing reference path; not validation of tapered jacket fabrication solids) |
| Streamlit startup | CI run 50165686340: startup smoke passed | PASS |

### Limitations and next acceptance work

1. Add a browser test that selects the tapered template, edits top X/Y dimensions, generates the model, and verifies displayed coordinates and leg connectivity.
2. Add CAD-to-FEM publish/readback regression specifically for a tapered generated jacket, including all joint coordinates, member endpoints, profiles and materials.
3. Add geometric checks for leg crossing, zero/near-zero member length, brace connectivity and practical taper limits for each bay.
4. Review the brace layout for alternate diagonal patterns and actual jacket design intent; the current diagonal connectivity is inherited from the existing four-leg template.
5. Add tubular intersection/saddle and fabrication-detail validation separately; the current template only generates analytical member centerlines.

**Disposition:** tapered four-leg template geometry and the named unit checks are PASS within the tested configuration. Browser verification of the new template selection and tapered-model CAD-to-FEM handoff remain **NOT YET VERIFIED**. This feature is not a jacket design approval or code compliance check. All engineering results remain **REVIEW REQUIRED**. No merge to `main` was performed.

## 15. Campaign C2 — dimensioned PIPE / BOX solid-section display

**Validation branch:** `audit/engineering-hardening`  
**Implementation commits:** `24fe717e4fb159eb7432007a4300870df4144d00`, `9d451ab75d02458b53d9316d2eb492bd9a295e1d`, `c1dc59f06442fd33b296b7fb3d1ef2565380ee11`, `2adfe74525ecaf49ff374eba1db1838624928729`, `ab6f6e79acbea761a2a65a4d39b74d45a4de5ec6`, and browser-test correction `31cacafa89fc94798f5a25e87296333776f9a8a2`.  
**CI evidence:** [Engineering validation guardrails run 50187589062](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50187589062) — **4/4 jobs PASS** (unit tests, OpenSCAD CAD reference, manual CAD browser, Streamlit startup smoke).

### Scope and implementation

- Structure Model Builder now offers two display modes: `Wireframe / Centerline` and `Section Solid · PIPE / BOX dimensions`.
- Solid preview creates a dimensioned hollow PIPE or rectangular hollow-section surface mesh using each member's section dimensions, local orientation and section roll.
- Existing centerline mode remains available. Invalid or unsupported section geometry falls back to centerline display with a warning rather than silently drawing an assumed section.
- The display is a visualization of individual member surfaces. It is not a boolean-unioned jacket solid, fabricated tubular joint, weld, saddle, bevel, root gap, or fabrication-tolerance model.
- It does not change the analytical centerline model or establish FEM mesh/connection stiffness, stress, strength or code capacity.

### Evidence

| Check | Evidence | Status |
|---|---|---|
| Section mesh construction | Unit tests cover PIPE and rectangular hollow sections, dimensions, finite coordinates, orientation and roll | PASS (implemented profiles and test cases) |
| Full tapered jacket integration | 4-leg tapered jacket with 16 joints and 40 members; alternating PIPE/BOX assignments and roll angles; every generated member surface is checked for finite coordinates and closed triangulated topology | PASS (tested jacket configuration) |
| Browser display selection and render | Chromium browser test selects solid display through the combobox keyboard interaction and waits for the Plotly rerender; asserts exactly 40 `mesh3d` traces | PASS (tested 40-member tapered jacket) |
| Existing CAD publish / FEM handoff browser path | Same browser regression workflow completes CAD generation and publication flow | PASS (tested workflow; not a full engineering FEM validation) |
| OpenSCAD independent reference | CI run 50187589062 completed the Manifold/OpenSCAD CSG reference comparison | PASS (reference geometry test scope; not validation of the jacket preview as a fabricated joint solid) |
| Unit regression | CI run 50187589062 unit-tests job passed | PASS |
| Streamlit startup | CI run 50187589062 startup smoke passed | PASS |
| Full guardrail CI | CI run 50187589062, all four jobs successful | PASS |

### Interpretation and limitations

- A closed mesh for each member confirms the tested surface topology; it does not establish watertight union of intersecting members as one fabricated structure.
- At brace-to-leg and brace-to-horizontal intersections, separate member meshes may overlap, penetrate or leave visually imperfect gaps. This preview does not solve tubular intersection trimming or connection geometry.
- Mesh display dimensions are taken from the selected member section data. Engineering validity of those section dimensions, material properties, connection details and code applicability remains a separate validation task.
- The browser test verifies the selected mode and trace count for the tested 40-member tapered model; it does not validate every profile family, every malformed assignment, every browser/frontend version, or large-model performance.
- The successful CI run is software regression evidence only. It is not independent engineering certification, API RP 2A compliance, or proof of production deployment.

### Next acceptance work

1. Add a junction diagnostic for each shared node: list connected member IDs, endpoint coordinates, centerline offsets, profile dimensions and local orientations; report disconnected/near-coincident geometry separately from legitimate shared-node connectivity.
2. Add intersection checks for leg–brace and leg–brace–horizontal cases, distinguishing surface overlap, clearance/gap, and centerline topology. Do not label a shared node as a fabricated joint.
3. Implement actual trimmed tubular saddle/bevel/root-face geometry only as a separately scoped geometry feature, with independent CAD/CSG reference cases and explicit geometric tolerances.
4. Add regression tests for mixed profile assignments, near-parallel members, acute/obtuse brace angles, small clearances and invalid section dimensions.
5. Keep A-03 and B-05 PARTIAL until node/member edit/delete, merge/connect, joint geometry and broader browser workflows are validated.

**Disposition:** dimensioned individual PIPE/BOX solid preview and the named 40-member browser/mesh regression are PASS within their explicit scope. A-03 and B-05 remain **PARTIAL**. The preview is not a fabrication-ready jacket solid or a design check. All engineering outputs remain **REVIEW REQUIRED**. No merge to `main` was performed.

## 16. Campaign C3 — shared-node member junction topology diagnostics

**Validation branch:** `audit/engineering-hardening`  
**Implementation commits:** `d82c93f61d17de54eb1f6d39c7535649a413083d` (diagnostic utility), `d8519ba61d5efba669069c6ff1c8953668771eb1` (unit tests), `4ad7a1417216b857fec087be30473c628d192715` (CAD Builder diagnostics panel), and `170a421535eeaed9779930a670db7230b5630082` (browser selector corrected to target the Streamlit expander summary).  
**CI evidence:** [run 50188021742](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50188021742) passed the implementation/unit/startup/OpenSCAD checks. Browser run [50188098121](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50188098121) exposed a test-selector mismatch (the expander is a `details/summary` element, not a button); the test now targets the visible summary directly. Corrected full regression run [50188772513](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50188772513) is running; final browser status is pending.

### Scope and implementation

- Added a topology-only diagnostic utility that builds member incidence at each canonical joint and lists shared joints with two or more incident members.
- For each shared joint, it reports connected member IDs, member types, section shapes and included centerline angles for every member pair.
- Distinct joint IDs whose coordinates are within a configurable 1e-6 m tolerance are reported as near-coincident. The tool does not merge nodes or mutate the model.
- Isolated joints, duplicate IDs, missing member endpoints, invalid coordinates and zero-length members are detected or rejected.
- Added an expandable diagnostics panel in Structure Model Builder so the report can be inspected from the current CAD draft.

### Explicit scope boundary

- This is a connectivity and centerline-coordinate diagnostic. It does **not** calculate PIPE/BOX surface intersection, penetration depth, minimum clearance, tubular saddle intersection curves, weld geometry, bevel/root face, or fabrication tolerances.
- A shared canonical node means the analytical members share a node ID; it does not prove their physical surfaces meet correctly or that the joint can transfer the design actions.
- No automatic node merge is performed, avoiding silent changes to the canonical model and FEM invalidation state.

### Tests and acceptance evidence

| Check | Evidence | Status |
|---|---|---|
| Three-member leg/brace/horizontal shared joint | Unit test asserts one shared joint, three incident members, all three pair rows and topology-only scope | REVIEW REQUIRED — CI pending |
| Tapered jacket topology | Unit test uses 16 joints and 40 members; asserts shared-node reports, no near-coincident joint pairs and no isolated joints | REVIEW REQUIRED — CI pending |
| Distinct near-coincident IDs | Unit test checks two distinct IDs separated by 2e-7 m are reported under 1e-6 m tolerance | REVIEW REQUIRED — CI pending |
| Invalid connectivity and zero-length members | Unit tests reject missing endpoint references and zero-length connectivity | REVIEW REQUIRED — CI pending |
| CAD Builder diagnostics panel | Streamlit startup and browser regression in run 50188021742 | REVIEW REQUIRED — CI pending |

### Next acceptance work

1. Add browser coverage that expands the diagnostics panel on a manually created CAD model and verifies the shared-node/member-pair report.
2. Add geometric surface-intersection diagnostics separately, using a robust solid/CSG reference for PIPE–PIPE, PIPE–BOX and BOX–BOX cases.
3. Extend tests to near-parallel axes, acute/obtuse brace angles, multiple braces at a chord, and tolerance sensitivity.
4. Keep B-05 PARTIAL until actual tubular-joint geometry and its independent geometric references are validated.

**Disposition:** the utility and UI are implemented, but Campaign C3 remains **REVIEW REQUIRED** until corrected full CI run 50188772513 completes. Unit tests already passed; browser and OpenSCAD jobs are still running. Even after software CI passes, the result will remain a topology diagnostic only, not physical joint-intersection validation or design acceptance. All engineering outputs remain **REVIEW REQUIRED**. No merge to `main` was performed.


## 17. Campaign D1 — sub-assembly breakdown and preliminary geometric BOQ

**Validation branch:** `audit/engineering-hardening`  
**Implementation commits:** `384a072` (initial assembly/BOQ engine and tests), `24c25b6` (Streamlit page and roadmap), `1bfcd26` (align tests with repository unittest runner), `782a612` (automatic elevation/type suggestions), `d695be8` and `10378fa` (suggestion regression tests), `144be92` (UI suggestion/apply workflow), `812fea0` (isolated 3D preview), `beb3c23` (embedded profile fallback), `2b771b3`/`dba4592`/`961bab3` (three-view SVG generator, tests and UI export), `51332ea`/`8baf9e0` (model-signature invalidation and assignment-editor invalidation), `c287bb8`/`93fdf90`/`6204a2e` (assembly-interface joint reporting), and `57d9013`/`14e3f33` (browser workflow for assembly breakdown and BOQ).  
**CI evidence:** run [50189382062](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50189382062) exposed a test-runner mismatch; corrected tests now use `unittest`. Run [50189710628](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50189710628) exposed a profile-catalog fixture assumption; the engine now permits member-embedded dimensions only when no catalog is supplied. Run [50190253554](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50190253554) passed unit tests, Streamlit startup and OpenSCAD reference; browser regression is still running. Run [50190286887](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50190286887) also passed unit tests and startup, with browser and OpenSCAD pending. Latest full run including assembly-interface reporting is [50190643949](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50190643949), queued.

### Scope and implementation

- Added a canonical-model assembly breakdown engine. Each member retains its source `member_id`; assignments cannot refer to unknown members or assembly IDs, and unassigned members are explicitly reported.
- Added automatic assembly suggestions by member type and midpoint elevation bands. The suggestion is reviewable and manually overridable; applying it explicitly replaces the current assembly assignments.
- Added an assembly 3D centreline preview with selection of one assembly, unassigned members, or the complete model.
- Added shared assembly-interface joint reporting wherever members assigned to different sub-assemblies meet at the same canonical joint ID.
- Added preliminary member schedule and grouped BOQ using PIPE annulus area or sharp-corner BOX hollow area, centreline length and section density.
- Added CSV export for member schedule and grouped BOQ.
- Added a three-view vector SVG arrangement sheet (front elevation, side elevation, plan) with member labels, projected dimensions, drawing number, revision and explicit NOT FOR FABRICATION notice.

### Explicit scope boundary

- Elevation/type grouping is a deterministic starting point only. It does not optimize lifting weight, transport dimensions, vessel deck limits, weld access, erection stability, or fabrication sequence.
- The 3D preview is centreline-only. It is not a dimensioned fabrication drawing, nor a physical assembly solid.
- Lengths are node-to-node centreline lengths, not saw/cutting lengths. No bevel, cope, saddle, root gap, weld volume/consumable, coating, wastage, nesting, or stock-length allowance is derived.
- PIPE mass uses nominal annulus area. BOX/RHS/SHS uses a sharp-corner approximation; corner radii and mill tolerances are excluded.
- Default density is 7,850 kg/m³ unless an explicit profile density is provided.
- Outputs are preliminary and must not be used as IFC fabrication or procurement documents.

### Tests and acceptance evidence

| Check | Evidence | Status |
|---|---|---|
| Preserve source member IDs and report unassigned members | `test_breakdown_preserves_source_member_ids_and_reports_unassigned` | REVIEW REQUIRED — CI pending |
| Reject unknown members/assemblies and invalid section geometry | Unit tests in `tests/test_fabrication_assembly.py` | REVIEW REQUIRED — CI pending |
| PIPE/BOX length, area and mass arithmetic | Independent closed-form test fixture | REVIEW REQUIRED — CI pending |
| Profile catalog and explicit density handling | Profile-catalog unit test | PASS — unit tests passed in run 50190253554; repeat pending on latest head |
| Automatic elevation/type grouping and cross-assembly interface joints | Unit tests for two bands, full assignment, invalid band count, missing node, and shared interface joint N2 | REVIEW REQUIRED — latest full CI pending |
| Streamlit page, automatic suggestion, 3D preview and BOQ generation | Browser test added in `tests/browser/test_manual_cad_browser.py`; run 50190286887 pending | REVIEW REQUIRED — CI pending |

### Next acceptance work

1. Complete browser regression using a manually drawn jacket: create/apply a suggested breakdown and generate the BOQ; then extend it to change one member assignment and verify the isolated preview and SVG export.
2. Add plan/front/side dimensioned assembly drawing sheets with stable drawing numbers, units, scales and revision metadata.
3. Add geometry-aware cut-length and connection-detail calculations only after fabrication geometry is independently validated.
4. Add XLSX/PDF drawing register, material take-off and BOQ exports with source-model signature and revision traceability.
5. Add lifting/transport constraints as explicit user inputs; do not infer them from member categories.

**Disposition:** the initial software implementation is present, but Campaign D1 remains **REVIEW REQUIRED** until corrected CI and browser regressions pass. It is not yet a fabrication drawing generator or fabrication-ready BOQ. All engineering outputs remain **REVIEW REQUIRED**. No merge to `main` was performed.
