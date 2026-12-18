# Sub-Assembly & Fabrication Drawing — implementation roadmap

## Implemented foundation (initial slice)

- Canonical member IDs are retained when assigning members to user-defined subassemblies.
- Unassigned members are reported; a member cannot be silently omitted from the source model.
- A preliminary member schedule reports member type, profile, material, node-to-node centreline length, and estimated mass.
- A grouped preliminary BOQ reports quantities, total centreline length, and estimated mass by assembly/profile/material/section.
- Initial Streamlit page: `9_Fabrication_Assembly_BOQ.py`.

## Quantity basis and limitations

- PIPE area uses the nominal annulus equation.
- BOX/RHS/SHS area uses a sharp-corner hollow rectangle approximation.
- Default steel density is 7,850 kg/m³; a profile may supply an explicit `density_kg_m3`.
- Reported length is node-to-node centreline length, not fabrication cut length.
- No bevel, cope, saddle, root gap, weld volume, weld consumable, coating, wastage, nesting, or stock-length optimization is calculated.
- Outputs remain `REVIEW REQUIRED`.

## Next implementation stages

1. Add rule-assisted breakdown by jacket leg, elevation/bay, face, and selected member sets; retain manual override.
2. Add assembly 3D isolation/explode view and assembly-level dimensions.
3. Extend the preliminary three-view SVG arrangement sheet into controlled GA sheets, then add member detail, connection detail, weld map, and cutting list.
4. Add verified connection/fabrication geometry before deriving cut lengths, bevels, weld quantities, and fabrication mass.
5. Add material take-off and BOQ export to XLSX/PDF with revision, units, source-model signature, and audit trail.
6. Add drawing register, revision comparison, superseded-document control, and browser regression using a manually built jacket.

No fabrication drawing or BOQ should be released as IFC until geometry, detailing rules, and independent engineering/fabrication review are complete.


## Current implementation status — 2026-12-18

- Rule-assisted grouping currently available: member type plus midpoint elevation bands; every source member is assigned once by the suggestion and remains manually editable.
- User-defined assembly register, member assignment editor, unassigned-member reporting, and cross-assembly interface-joint reporting are available in the Streamlit workspace.
- Assembly isolation preview is available as a 3D centreline view.
- A preliminary three-view SVG arrangement sheet can be generated for a selected assembly, with drawing number and revision fields. It is explicitly marked NOT FOR FABRICATION and REVIEW REQUIRED; it is not a dimensioned fabrication detail.
- CSV exports are available for member schedule and grouped preliminary BOQ.
- Source-model signature invalidates cached BOQ when the canonical model changes.
- The test module `tests/test_fabrication_assembly.py` uses the repository's `unittest` framework. CI run #1144 was executed against an earlier snapshot where that module imported `pytest`, which was not installed in the unit-test job; the currently fetched branch version no longer imports `pytest`. A fresh CI run is required to verify the corrected snapshot.

## Immediate next engineering work

1. Add a deterministic breakdown mode by jacket face and bay/elevation using member endpoint coordinates and topology, while preserving manual overrides and reporting ambiguous diagonal members.
2. Replace centreline-only assembly preview with section-solid isolation using the existing PIPE/BOX mesh builder.
3. Improve the SVG drawing with explicit dimension chains and member schedule table; continue to label it arrangement-only until connection geometry and fabrication rules are validated.
4. Add XLSX export with separate assembly register, member schedule, grouped BOQ, and quantity-basis/limitations sheets.

All current outputs remain preliminary and `REVIEW REQUIRED`.

## Campaign D1 — geometry-assisted jacket assembly grouping and solid preview

- Added fabrication_jacket_rules.py to group complete source members by plan-extreme corner legs or one of four plan-extreme faces, then by midpoint elevation band.
- Every source member is assigned at most once. Members whose endpoints occupy different elevation bands are flagged as boundary-crossing; the source member is not split or duplicated.
- Members that cannot be mapped confidently to one face are classified as CROSS-FACE-REVIEW and require manual allocation.
- Added unit tests for leg/face classification, ambiguous cross-face members, elevation-boundary crossing, unique assignment, and invalid geometry/tolerance.
- Connected the rule engine to the Sub-Assembly Streamlit page with classification tables, warnings, and an explicit apply action that replaces current assignments only after user confirmation.
- Upgraded assembly preview to use the existing hollow PIPE/BOX section mesh builder and profile catalog. Invalid or incomplete section definitions fall back to centreline display and are counted transparently.
- Display meshes remain visualization-only; no boolean union, physical tube intersection, cut/cope/bevel, weld geometry, or fabrication tolerances are inferred.
- Commits: f7d4bc0 (rules), 2810766 (tests), 786e3c0 (UI grouping), dbf8af4 (solid preview).
- Validation: awaiting a fresh repository CI run for this campaign.

## Next steps

1. Add a manual bay/face override and a clear report for members that cross more than one assembly zone.
2. Add section-solid browser assertions for a manually constructed model.
3. Extend arrangement SVG with dimension chains, member schedule and material labels.
4. Add XLSX export with Assembly Register, Member Schedule, Material BOQ and Calculation Basis.
5. Do not calculate cut length, weld volume or connection prep until actual connection/fabrication geometry and detailing rules are validated.

All outputs remain preliminary and REVIEW REQUIRED.

## Campaign D2 — dimensioned arrangement sheet and four-sheet XLSX

- Three-view SVG arrangement sheets now include coordinate-based dimension chains at distinct projected model stations and overall projected dimensions.
- Added a member/material schedule to the SVG with member mark, type, profile/section dimensions when stored on the member, material and model-derived centreline length. This is an arrangement schedule, not a fabrication cutting list.
- Added XLSX export with exactly four worksheets: Assembly Register, Member Schedule, Material BOQ, Calculation Basis.
- Calculation Basis records source-model SHA-256 signature, project/drawing/revision, member counts, centreline-length basis, nominal section-area assumptions, density source/default, estimated-mass formula and excluded fabrication quantities.
- Cut length, bevel, cope, saddle, root gap, weld quantities, coating, wastage and fabrication tolerances remain intentionally uncalculated pending validated connection geometry and approved fabrication rules.
- Added workbook tests for worksheet names, traceability and explicit calculation limitations.
- All drawing and workbook outputs remain PRELIMINARY / REVIEW REQUIRED / NOT FOR FABRICATION, PROCUREMENT OR IFC.

- Follow-up: drawing generation now merges section and material attributes from the canonical profile catalog before rendering the SVG schedule. Unit assertions cover the overall dimension label and schedule headings.


## Campaign D2 — verification and cache invalidation follow-up (2026-12-18)

- Added deterministic SHA-256 source-model signature helper covering canonical joints, members and profile catalog.
- Centralized BOQ invalidation for assembly assignment edits, suggestion replacement, clearing assemblies, orphan-assignment cleanup and manual assignment-editor changes. An assignment edit clears both the cached BOQ result and its stored source signature.
- Canonical source-model changes are compared against the signature captured with the cached BOQ. A mismatch clears the prior BOQ and signature and raises a stale-model notice; unchanged source geometry retains the cache.
- Unit tests cover assignment invalidation, changed canonical coordinates invalidating the old BOQ/signature, and unchanged canonical geometry preserving the cache.
- Main Structure Model Builder now reports the number of members rendered as section-solid meshes. Browser regression selects Section Solid, asserts the 40/40 mesh-render status and independently checks the Plotly graph contains 40 Mesh3d traces for the 40-member tapered jacket.
- Browser regression also downloads and inspects the three-view SVG (front, side and member/material schedule, with NOT FOR FABRICATION / REVIEW REQUIRED notices) and the four-sheet XLSX. The XLSX test verifies ZIP/OOXML signature, exact sheet names, status and a 64-character SHA-256 value in Calculation Basis.
- CI validation for code snapshot `a02e74a33f747215a51bee45c550298e831fb406`: GitHub Actions run [#50248742624](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50248742624) completed SUCCESS, all 4/4 jobs:
  - `unit-tests`: PASS — 562 tests, 1 skipped.
  - `manual-cad-browser`: PASS — all 3 browser tests passed, including the 40-mesh tapered jacket and SVG/XLSX download checks.
  - `streamlit-startup-smoke`: PASS.
  - `openscad-cad-reference`: PASS — independent OpenSCAD boolean reference test passed.
- This CI result validates the code snapshot above. The roadmap-only follow-up commit does not alter the tested engineering code.
- All drawings and BOQ remain PRELIMINARY / REVIEW REQUIRED / NOT FOR FABRICATION, PROCUREMENT OR IFC. No fabrication cut lengths, bevels, copes, saddles, root gaps, weld quantities or tolerances are inferred.


## Campaign D3 — member detail and connection review foundation (2026-12-18)

- Added `member_connection_detail_drawings.py` with a model-derived member detail SVG: member ID, start/end joints and coordinates, centreline length, section profile dimensions, material, local-Y reference, roll input and assigned end-connection types.
- The member sheet labels centreline length explicitly as NOT CUT LENGTH. It does not infer end-preparation, bevel, cope, weld size or weld quantity.
- Added a connection-detail readiness gate that enumerates shared-node incidence and assigned profile/connection inputs. It explicitly reports `surface_intersection_verified = false` and `fabrication_detail_eligible = false`.
- Added a connection review SVG listing incident members and connection assignments. This is a topology review schematic, NOT a fabricated joint geometry drawing.
- The connection gate identifies current blockers: no physical surface intersection / penetration geometry, no validated cope/saddle/bevel/root-gap/end-preparation geometry, and no approved detailing rule plus independent review record.
- Added unit tests for member centreline length and profile data, invalid section rejection, connection incidence, blocked fabrication eligibility, SVG validity and review warnings.
- This is a geometry/data-contract foundation only. It does not claim that a physical connection has been geometrically solved or validated. A later stage must implement and independently validate true member surface intersection and end-preparation geometry before any fabrication-detail or quantity workflow can be enabled.
- CI for Campaign D3 code snapshot 954caaf022c96c206a35a35bf10f6c427edae348 completed SUCCESS in GitHub Actions run #50252071053: all four jobs passed (unit-tests, streamlit-startup-smoke, manual-cad-browser, openscad-cad-reference).

All outputs remain `PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC`.


## Campaign D4 — tubular physical connection geometry (2026-12-18)

- Added tubular_joint_geometry.py for model-derived PIPE local frames, with joint-outward member axis, orthonormal local Y/Z basis, optional local-Y reference and section roll.
- Reads PIPE OD and wall thickness from the member or canonical profile catalog and derives outer and inner radii. Rejects missing/non-finite/invalid wall dimensions and near-parallel cylinder pairs.
- Added sampled implicit-cylinder intersection curves for all four outer/inner surface pairings: outer/outer, outer/inner, inner/outer and inner/inner. Each point stores member stations and both surface residuals.
- Chord-axis treatment extends through the selected joint in both directions so a brace saddle is not incorrectly represented as only a half-cylinder intersection. If multiple LEG members meet at a node, the chord must be selected explicitly.
- Added an adapter from canonical joints/members/profiles to the existing Trimesh-Manifold hollow-tube solid builder. It supports saddle-only Boolean trimming against the chord while explicitly disabling bevel preparation. The existing bevel-preparation default remains unchanged for existing callers.
- Added a Streamlit workflow under the selected assembly connection: build saddle-only geometry, inspect local frames and surface residuals, and view the hollow member solids with sampled outer/outer intersection curves in 3D.
- Added analytic tests for orthonormal frames, expected perpendicular equal-cylinder intersection point, inner/outer curve availability, invalid PIPE dimensions, unsupported sections and parallel-axis rejection.
- Added an OpenSCAD CSG comparison test for geometry built from the actual canonical model adapter. It verifies watertight branch solid, independent saddle residual check, and OpenSCAD-vs-Manifold relative volume agreement within 3%. Existing OpenSCAD reference scenarios remain in place.
- Scope is deliberately saddle-only. No bevel, cope allowance, root gap, cut length, weld size or weld quantity is generated by the new model adapter. Geometry remains ideal straight circular cylinders; eccentricity, ovality, taper, measured tolerances, weldability and structural connection capacity are not covered.
- CI for Campaign D4 code snapshot bd6cbf78b27a8b4d2cc223e95b50d86b9b5adda9 completed SUCCESS in GitHub Actions run [#50254346756](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50254346756): all four jobs passed (unit-tests, streamlit-startup-smoke, manual-cad-browser, openscad-cad-reference). Unit tests: 573 passed, 2 skipped. The OpenSCAD reference job ran both the existing independent CSG scenarios and the new model-adapter saddle-only comparison; both tests passed. The CI-tested code snapshot is the commit above; this following roadmap-only update does not change engineering code.

All outputs remain PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC.


## Campaign D5 — tubular saddle mesh convergence (2026-12-18)

- Added a resolution-sensitivity runner for saddle-only Boolean solids at increasing circumferential section counts. It records per-member volume, surface area, watertightness and winding consistency at every resolution.
- Successive-resolution relative changes are calculated for volume and surface area. The final pair must meet the configured numerical study thresholds (initial UI defaults: volume 1%, surface area 2%); all resolutions must retain valid topology and independent saddle checks.
- Added a Streamlit action in Fabrication Assembly BOQ to run 48 / 72 / 96 / 128 circumferential sections and display the convergence table. Results are tied to source-model signature and selected joint.
- Convergence status is explicitly a numerical geometry gate only. It never grants fabrication release and does not prove physical accuracy, weldability or structural capacity.
- Added tests for converged and non-converged results, successive volume/area changes, and invalid resolution sequences.
- CI for latest D5 code snapshot 7e2acf95f80fb6f443bc7b59225d5006c7008118 completed SUCCESS in GitHub Actions run [#50255545923](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50255545923): all four jobs passed (unit-tests, manual-cad-browser, streamlit-startup-smoke, openscad-cad-reference). Unit tests: 576 passed, 2 skipped.

## Campaign D6 — eccentric / offset tubular intersection curves (2026-12-18)

- Extended the analytical tubular joint geometry API with explicit joint_end_offsets_m, a mapping from incident member ID to a finite 3D end offset in metres at the selected joint.
- Offset members receive a shifted end origin and a recomputed axis, length and orthonormal local frame toward the unchanged far endpoint. All outer/inner surface-pair intersection curves are then recomputed from the offset member axes.
- The result explicitly reports whether the selected joint is eccentric/offset and records each applied offset. Unknown member IDs, non-finite offsets and zero-length offset members are rejected.
- Boolean saddle solids are intentionally blocked when any non-zero offset is supplied. The current common-node Trimesh-Manifold and OpenSCAD references are not valid evidence for eccentric geometry; an offset-aware CSG adapter and independent reference must be developed before solid trimming.
- Added tests for shifted frame origins, changed intersection curves, residual checks, invalid offsets, and the offset-solid safety gate.
- CI validation is pending for the D6 code and tests. No physical offset-joint project model has yet been qualified.
- No cut length, bevel, cope, root gap, weld quantity or structural capacity is calculated.

All outputs remain PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC.


## Campaign D6.2 — offset-aware saddle-only solid geometry (2026-12-18)

- Extended the hollow tubular solid builder with per-member joint-end offsets in metres. Each offset is applied to the endpoint at the nominal joint; member axes are then defined from the translated endpoint to the unchanged far endpoint.
- The chord cutter is translated to the selected chord's offset origin and extended along its recomputed axis. Branch solids are trimmed against that offset-aware chord cylinder.
- The independent quadratic saddle reference is evaluated from each branch's translated origin and the translated chord cutter axis. The OpenSCAD CSG reference uses the translated member endpoints and the same explicit chord cutter coordinates, with a separate Boolean engine.
- The canonical model adapter now passes its joint-end offsets into the solid builder. Offset saddle-only solid generation is enabled; offset bevel preparation remains explicitly blocked.
- Added an OpenSCAD regression for an eccentric brace joint. It checks watertightness, winding consistency, positive branch volume, independent saddle residual status and OpenSCAD-vs-Manifold relative volume agreement within 3%. Added guard tests for unknown member offsets and blocked bevel preparation.
- CI validation: GitHub Actions run [#50261293145](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50261293145), code snapshot `f62144f56d3ecf1594e279c225d714ea5c804867`, completed SUCCESS with all four jobs passing. Unit tests: 581 run, 3 skipped. OpenSCAD CAD reference: 4 tests passed, including the eccentric brace saddle comparison. Manual CAD browser: 3 tests passed. Streamlit startup smoke: passed. The independent eccentric saddle quadratic retains the projected branch-joint offset relative to the chord axis; this term vanishes for the common-node case.
- The supported geometry remains ideal straight circular cylinders with translated member ends. This does not qualify multi-member fabrication, measured eccentricity tolerances, ovality, taper, bevel, cope, root gap, cut length, weld quantity or structural capacity.

All outputs remain PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC.


## Campaign D6.3 — offset geometry verification matrix (next validation stage)

- Expand eccentric-joint verification beyond the single demonstrated Y-offset case: isolated X, Y and Z offsets, combined three-axis offsets, and brace inclination cases spanning representative acute and obtuse configurations where the geometry remains well-conditioned.
- Add a three-member LEG–BRACE–HORIZONTAL offset scenario with an explicitly selected chord. Verify that every offset member frame and pairwise intersection curve is recomputed from its translated endpoint; reject ambiguous chord selection and degenerate/near-parallel intersections.
- For supported saddle-only solid cases, compare Manifold results with independently generated OpenSCAD CSG. Record watertightness, winding, positive volume, independent saddle residuals, and volume agreement; do not relax tolerances to obtain a pass.
- Extend mesh-resolution sensitivity to eccentric cases and report volume/surface-area convergence separately for each trimmed member. Convergence remains a numerical geometry check, not physical or fabrication qualification.
- Preserve the explicit bevel-preparation block for offset joints. No cut length, cope allowance, bevel, root gap, weld quantity or structural capacity is enabled by this campaign.
- D6.3 remains pending implementation and CI.

All outputs remain PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC.

## Campaign D6.3 — eccentric intersection verification matrix and multi-member chord governance (2026-12-18)

- Added an offset verification matrix covering independent X, Y and Z offsets and a combined XYZ offset. Tests verify translated local-frame origins, eccentric-joint flags, sampled outer/outer intersection availability and residuals below 1e-8 m.
- Added a brace-inclination matrix at 30°, 45°, 60°, 120°, 135° and 150° with a transverse eccentric offset. All cases retain a sampled intersection and residuals below 1e-8 m.
- Multi-member analytical joints (three or more incident members) now require an explicit `chord_member_id`; the adapter no longer silently chooses a chord based on a single LEG classification. A three-member LEG–BRACE–HORIZONTAL test verifies the explicit selection and all three pairwise intersection results.
- Eccentric mesh-convergence inputs are supported by the D5 resolution-sensitivity runner. The selected offsets and eccentric-joint flag are retained in its result so runs can be traced to their geometry inputs.
- CI run [#50263346095](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50263346095) completed SUCCESS, all four jobs passed: unit-tests, OpenSCAD CAD reference, manual CAD browser and Streamlit startup.
- CI run [#50263424860](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50263424860) completed SUCCESS, all four jobs passed on the latest D6.3 test snapshot, including the brace-inclination matrix.
- Relevant code/test commits: `dc7776691d7e94e3e5b08ff12b04fe037680b65a`, `328e75efcc54ecc0c3e64f2dda9a8d6c03f15456`, `06e1454ae4f8cea6369f4e961c93bf34537d5d5e`, `5da2f4f65c447fd66f41d127c5cc5bd829c34598`, `eafa739b486f9471d4e7eb35e74fd1a89a94005d`, and `fa9868cfa0e6b8b0e1e67e1cd7ae398fa4025270`.
- Scope remains analytical surface-intersection verification plus the existing eccentric two-member saddle-solid/OpenSCAD reference. The three-member case is currently validated for analytical pairwise curves and explicit chord governance; an independent multi-member eccentric Boolean reference has not yet been established.
- No bevel, cope, root gap, cut length, weld quantity, fabrication tolerance qualification or structural connection capacity is released by this campaign.

### D6.3 close-out and next validation

- D6.3's implemented analytical and regression scope above is CI-green. The broader eccentric solid qualification remains open.
- Next: extend the independent OpenSCAD/Manifold reference matrix to multiple eccentric directions and brace inclinations; add offset-aware mesh-convergence regression for at least one eccentric geometry; then assess whether multi-member solid trimming needs a distinct multi-chord/cutter definition rather than assuming one chord cutter is sufficient.
- Do not enable fabrication cut-detail, bevel/cope or weld-quantity calculations from these results. Maintain PRELIMINARY / REVIEW REQUIRED / NOT FOR FABRICATION / PROCUREMENT / IFC status.

### D6.3 follow-up — independent CSG and eccentric convergence regression

- The expanded eccentric saddle OpenSCAD matrix covers brace inclinations 30°, 60° and 120° with offsets along X, Y and Z respectively. It checks independent saddle-reference status, watertightness/winding, positive branch volume and OpenSCAD-vs-Manifold volume agreement within 3%.
- CI run [#50284536877](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50284536877) completed SUCCESS (4/4 jobs) for roadmap and D6.3 matrix snapshot `834c651948d708010caad00fd81f50a2466acc27`.
- CI run [#50284574796](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50284574796) completed SUCCESS (4/4 jobs) for expanded OpenSCAD eccentric matrix snapshot `9c31eaa1c19bbd204b15afb44c4af2227b8478d9`.
- Added an integration regression using an actual eccentric LEG–BRACE geometry at 48 and 64 circumferential sections. It checks offset provenance, per-resolution member identity, topology validity and independent saddle checks. This regression is queued for CI verification; it does not assume mesh convergence passes merely because the topology checks pass.
- The convergence result remains a numerical geometry gate only. A failed final resolution-pair tolerance remains REVIEW REQUIRED, and fabrication release eligibility remains false.

### D6.3 follow-up — CI close-out (2026-12-18)

- The actual eccentric LEG–BRACE mesh-convergence integration regression passed in the unit-test job: 588 tests ran, OK, with 4 skipped in the generic unit environment (OpenSCAD-specific checks run in the dedicated OpenSCAD job).
- GitHub Actions run [#50285134280](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50285134280) completed SUCCESS; all four jobs passed: unit-tests, OpenSCAD CAD reference, manual CAD browser and Streamlit startup.
- GitHub Actions run [#50285164819](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50285164819) completed SUCCESS; all four jobs passed: unit-tests, OpenSCAD CAD reference, manual CAD browser and Streamlit startup.
- D6.3's implemented eccentric analytical matrix, supported saddle CSG checks and eccentric mesh-topology/convergence integration regression are CI-green. This does not qualify multi-member branch-to-branch interference, bevel/cope/root gap, fabrication tolerances, weld sizing/quantity or structural joint capacity.
- Next geometry investigation: establish whether a multi-member joint requires explicit branch-to-branch trimming and an independent multi-cutter reference. Keep this separate from FEM/design qualification.

All outputs remain PRELIMINARY — REVIEW REQUIRED — NOT FOR FABRICATION / PROCUREMENT / IFC.


## Campaign F1 — geometric stiffness kernel foundation (2026-12-18)

- Audited the current FEM foundation: it is a first-order linear elastic 3D Euler–Bernoulli frame solver. Its module-level documentation explicitly excludes geometric nonlinearity, P-Delta, buckling, shear deformation, plasticity, fatigue and joint flexibility.
- Added an isolated 2D beam-column geometric stiffness kernel for local bending DOFs [v_i, rz_i, v_j, rz_j]. The axial-force sign convention is explicit: tension positive and compression negative; the kernel returns the signed 4x4 cubic-Hermite geometric stiffness contribution.
- Added tests for the closed-form coefficient matrix, symmetry, linear axial-force scaling, tension/compression sign reversal, zero axial force, and invalid/nonfinite inputs.
- This is an element-kernel foundation only. It is NOT yet assembled into the 3D frame solver and does not provide a second-order equilibrium iteration, load stepping, imperfection modelling, residual stress, eigenvalue buckling, or member design checks.
- Next gate: add an independent pinned-column stability benchmark and verify the geometric stiffness contribution against an analytical beam-column formulation; then design a separate iterative second-order solver API while preserving the existing linear solver and its regression baselines.

All FEM outputs remain PRELIMINARY — REVIEW REQUIRED. No design certification or engineering release is implied.


### F1 follow-up — pinned–pinned Euler eigen-benchmark CI close-out (2026-12-18)

- Added a mesh-based pinned–pinned Euler column benchmark using the isolated 2D cubic-Hermite elastic and unit-compression geometric stiffness matrices. The smallest positive generalized eigenvalue is compared with the analytical reference P_cr = pi^2 E I / L^2.
- The benchmark records mesh-wise numerical and analytical critical loads, relative error trend, and a REVIEW REQUIRED status. It is a narrowly scoped analytical verification case, not a general buckling solver.
- Regression checks cover mesh-refinement trend, analytical/numerical load reporting, and rejection of invalid inputs.
- GitHub Actions run [#50290854240](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50290854240) completed SUCCESS with all four jobs passing.
- GitHub Actions run [#50290876880](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50290876880) completed SUCCESS with all four jobs passing. The unit-test job ran 596 tests successfully; 4 were skipped in the generic unit environment because OpenSCAD CLI is not installed there.
- OpenSCAD-specific checks remain covered by the dedicated OpenSCAD CI job. The benchmark does not validate frame-level stability, imperfections, residual stresses, material nonlinearity, post-buckling response, or code-based member capacity.
- Next validation gate: add independently derived column cases with other idealized end restraints and multiple slenderness ratios, retaining the existing pinned–pinned case as a regression anchor. Only after those cases are stable should the work proceed to a separate 3D frame P-Delta equilibrium-iteration design.
- Preserve the first-order linear FEM solver and its existing regression baselines unchanged.

All FEM outputs remain PRELIMINARY — REVIEW REQUIRED. No design certification or engineering release is implied.


### F1 follow-up — classical column end-restraint benchmark CI close-out (2026-12-18)

- Added a separate ideal-column eigenvalue benchmark for fixed-free, fixed-pinned, and fixed-fixed restraints, retaining the pinned-pinned Euler benchmark as the prior regression anchor.
- Analytical roots use mu = pi/2 (fixed-free), mu = 4.493409457909064 (fixed-pinned, first positive root of tan(mu) = mu), and mu = 2 pi (fixed-fixed), with P_cr = mu^2 E I / L^2.
- The benchmark assembles elastic and unit-compression geometric stiffness matrices from cubic-Hermite beam elements and compares the lowest positive real eigenvalue with the corresponding classical reference.
- Added regression coverage for end-restraint analytical loads, mesh-refinement error reduction, length/slenderness scaling (doubling length reduces analytical critical load by a factor of four), and invalid restraints/mesh inputs.
- CI run [#50292148095](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50292148095) completed SUCCESS, all four jobs passed; unit tests ran 596 tests, 4 skipped.
- CI run [#50292153307](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50292153307) completed SUCCESS, all four jobs passed; unit tests ran 599 tests, 4 skipped.
- These are ideal prismatic Euler-Bernoulli column eigenvalue verification cases only. They do not establish general frame stability, second-order equilibrium, imperfections, residual stress, material nonlinearity, post-buckling behavior, or design-code resistance.
- Next gate: add an independently derived slenderness sweep across more than one section/material set and verify nondimensional scaling. After that, design a separate 3D frame P-Delta iteration implementation with load stepping, tangent stiffness, convergence criteria, and force/moment equilibrium residual checks. Keep it isolated from the first-order linear solver until independently validated.

All FEM outputs remain PRELIMINARY — REVIEW REQUIRED. No design certification or engineering release is implied.

### F1 follow-up — ideal-column slenderness sweep CI close-out (2026-12-18)

- Added `column_slenderness_sweep` for multiple material/section/length cases. It reports radius of gyration, effective-length factor, KL/r, analytical Euler critical load/stress, and normalized stress.
- The sweep cross-checks the nondimensional Euler relation `(F_cr / A) / E = pi^2 / (KL/r)^2` for fixed-free, pinned-pinned, fixed-pinned, and fixed-fixed ideal end restraints.
- Regression cases cover two steel-like section/material sets and an aluminium-like section, verify the normalized relation to 1e-12 relative tolerance, and retain mesh-refinement error checks. Invalid, duplicate and non-finite cases are rejected.
- CI run [#50293101599](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/50293101599) completed SUCCESS, all four jobs passed. The unit-test job ran 601 tests successfully, with 4 skipped in the generic unit environment.
- This sweep is an analytical Euler scaling verification only. It is not an AISC/API/ISO column curve, resistance factor, local-buckling check, imperfection-sensitive member resistance, or design-code check.
- Next gate: independent 3D frame P-Delta formulation design and verification plan. Keep the new second-order implementation isolated from the existing first-order linear FEM solver. Before implementation, define load stepping, tangent stiffness assembly, displacement/force convergence, global equilibrium residuals, and comparison cases against an independent solver/reference.

All FEM outputs remain PRELIMINARY — REVIEW REQUIRED. No design certification or engineering release is implied.

### F1 next phase — 3D frame P-Delta formulation plan

- Added `engineering_validation/geometry/FEM_PDELTA_IMPLEMENTATION_PLAN.md` as a design gate for an isolated second-order solver module.
- The plan defines the proposed API, 3D 12x12 geometric-tangent derivation requirements, axial-force sign convention, local/global transformation, load stepping, Newton convergence and force/moment residual reporting.
- Verification is staged: element-level matrix checks, single-member beam-column references, portal/space-frame benchmarks, load-step sensitivity and preservation of all first-order FEM baselines.
- Immediate implementation is restricted to the independently derived 3D element geometric-stiffness matrix and unit/reference tests. Global P-Delta equilibrium iteration is explicitly blocked until those tests and single-member benchmarks are CI-green.
- No P-Delta solver or design-check capability is claimed by this planning document.

All FEM outputs remain PRELIMINARY — REVIEW REQUIRED. No design certification or engineering release is implied.
