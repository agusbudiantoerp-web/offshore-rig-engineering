# Application test readiness gate

**Status: NOT READY FOR USER APPLICATION TESTING**

This gate prevents the Streamlit interface from being treated as ready merely because source checks or unit tests pass.

## Completed application-source hardening

- Chat invocation is gated by an explicit submitted prompt.
- Conversation history is session-local and passed explicitly; the previous shared hard-coded checkpointer thread is removed.
- User-facing errors no longer echo raw exception details.
- API keys can be supplied through a local ignored config file, environment variable or Streamlit Secrets.
- Runtime dependency manifest and deployment instructions are tracked.
- The live tool schema accepts finite floating-point engineering inputs and applies shared pipelay preflight before inherited equations.
- Static source regression tests cover these contracts.
- The agent system prompt now requires explicit unit labelling and disclosure of unverified finite-friction and stress-model assumptions. It prohibits interpreting stress ratios as code acceptance or reporting PASS/SAFE/operational approval from a numerical result.

## Numerical/engineering blockers

- The reviewed PDE now explicitly enforces the fixed lower-end dynamic clamp. Distributed seabed contact along any finite laid pipe length is still not modeled; this must be dispositioned against the intended suspended-span-only scope or derived and validated as a distributed weak-form contribution.
- PDE static analysis is a pipe-preload solve under a prescribed upper-boundary surge wrench, not a coupled static vessel hydrostatic equilibrium. Confirm this is the intended scope and label reports accordingly; do not claim coupled vessel equilibrium.
- Static PDE equilibrium has no physically scaled residual acceptance tolerance. Raw force/moment residual norms cannot be compared using an arbitrary single threshold.
- Static pipelay finite-friction recurrence remains unverified; only the frictionless limit has an independent benchmark.
- Static pipelay stress interaction algebra is checked, but omitted shear, external-pressure transfer, coating interaction and installation allowables remain unresolved.
- Monopod frequency-dependent roots are conditional on an unconfirmed interpretation of the empirical soil-fit functions; the stiffness matrix symmetry/coupling still needs source derivation.

## Gate before user testing

1. Close or explicitly disposition each load-path/model-form blocker above with source-backed derivation.
2. Define physically meaningful characteristic scales and acceptance criteria for static equilibrium.
3. Add independent numerical benchmarks for the unresolved finite-friction and stress/pressure formulations.
4. Obtain green CI on the final branch head.
5. Only then run a controlled Streamlit startup/tool-call smoke test in a preview deployment, with credentials supplied through secrets and no production design case.
6. After that smoke test passes, notify the user that application testing can begin.

Unit tests, AST/source checks and helper-level analytical identities are not application runtime tests, numerical solver validation, engineering verification, or design approval. Do not merge the draft PR or deploy to production without explicit approval.


## Latest verified static CI checkpoint — 2026-12-15

- Branch head at this checkpoint: `e82af96ecc9c5bd14cb54c1e47cf80d5290ec6f3`
- Unit/guardrail tests: **152 passed** ([GitHub Actions run 49403261396](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49403261396)).
- The Streamlit API-key configuration contained a duplicated Streamlit Secrets fallback block. The redundant second block was removed without changing configuration precedence or solver behavior, and a regression test now requires exactly one Secrets fallback.
- This checkpoint validates helper-level tests and source guards only. It does not execute the Streamlit application or any engineering notebook, and does not close the numerical/model-scope blockers above.
- Application test status remains **NOT READY**.

## Latest Streamlit chat-response hardening — 2026-12-15

- Added `engineering_validation/chat_response.py` to extract the latest displayable assistant response from LangGraph message sequences. It accepts LangChain AI message objects and text-block content, ignores tool messages, and fails closed when no assistant text is available.
- Updated `ocean_intella/quacking_dolphin/app.py` to validate the agent result before rendering it instead of blindly indexing and stringifying the final message object.
- Added four focused helper tests and a source guard for the UI integration.
- Code/test checkpoint: `84996240626882333e16ec2a74cb412c0c8767c7`; **157 tests passed** in [GitHub Actions run 49403982424](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49403982424).
- This remains a pure response-format/UI robustness check. No Streamlit runtime, LLM API call, engineering tool execution, solver, or notebook was run. Numerical/model-scope blockers listed above remain open; application test status remains **NOT READY**.


## Branch-head verification — 2026-12-15

- Latest code/test hardening remains in commit `84996240626882333e16ec2a74cb412c0c8767c7`; its focused response-extraction regression coverage is included in the 157-test suite.
- Readiness documentation was reconciled in commit `b1a7f2a0e12e71bccc3894bf9c6785d5f585aa97`.
- Verified GitHub Actions push run for that exact branch head: [run 49404064920](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49404064920), conclusion **success**. The run corresponds to the same 157-test validation suite.
- This confirms the final recorded branch head is green for static/unit validation. It does not close the numerical/model-form blockers or authorize manual application testing.
- **Application test status remains NOT READY.** Do not launch a Streamlit preview smoke test until the engineering blockers above have documented dispositions and the remaining acceptance criteria are independently supported.


## Live pipelay tool consolidation — 2026-12-15

- Removed the duplicated static pipelay equation implementation from the Quacking Dolphin agent tool.
- The live tool now delegates to `engineering_validation.static_pipelay_adapter.run_validated_static_pipelay`, which performs shared preflight and calls the canonical inherited solver.
- The tool result now exposes top tension in both kN and explicitly labelled tonne-force, and carries the adapter's preliminary-only assessment status.
- Source guards were aligned to verify the canonical solver's catenary/stress equations and the live adapter integration.
- No engineering equation in the canonical solver was changed; no notebook or Streamlit runtime was executed.
- CI is being re-run against the updated branch head. This integration does not close the outstanding finite-friction, stress/pressure, PDE model-scope, or equilibrium-residual blockers.
- Application test status remains **NOT READY**.


## Latest verified branch-head checkpoint — 2026-12-15

- Live Quacking Dolphin pipelay tool now delegates to the canonical inherited solver through the shared validated adapter; tension is returned with explicit kN and tonne-force fields.
- Regression guards now follow the canonical solver source rather than the removed duplicate equations.
- Latest code/test commit: `1b8591ccde8a28eae6b8d3cc624542d5e2a1f505`.
- GitHub Actions push run [49406015069](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49406015069) completed successfully: **159 tests passed**.
- Intermediate runs on earlier commits exposed stale source guards that still expected the former duplicated tool equations and whitespace-specific solver text. Those guards were corrected to check the canonical solver and adapter contract; the latest run above is green.
- This CI run covers unit tests and source guards only. It does not run the Streamlit application, invoke the LLM/API, execute engineering notebooks, or validate the finite-friction/contact/stress model assumptions.
- **Application test status remains NOT READY.** Remaining engineering dispositions and a controlled preview smoke test are still required before user testing.


## Latest configuration and branch-head checkpoint — 2026-12-15

- Quacking Dolphin startup now tolerates an absent LLM API key: the Streamlit page can load and show configuration guidance instead of failing during module import.
- A whitespace-only `OPENAI_API_KEY` is normalized to missing configuration, avoiding a false configured state followed by an authentication failure.
- The chat input is disabled while the key is missing; no key is committed to the repository.
- Live static pipelay execution continues through the validated adapter and canonical inherited solver. No solver equation or engineering output was modified.
- Added regression coverage for the missing-key and whitespace-only-key states.
- Latest code/test commit: `dc653d9598ea2c1df16df083963b5b729c4cee26`.
- GitHub Actions push run [49408108106](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49408108106) completed successfully: **162 tests passed**.
- The suite covers unit tests and source guards. It does not launch Streamlit, call the LLM/API, execute notebooks, or provide engineering verification/sign-off.
- The branch remains separate from `main`; PR #1 remains draft and unmerged.
- **Application test status remains NOT READY.** Outstanding numerical/model-form dispositions and a controlled preview smoke test are still required.


## Agent limitation-disclosure hardening — 2026-12-15

- Updated the Quacking Dolphin system prompt to preserve tool units (tonnef and kN as separate values), describe stress ratios as model-reported only, and disclose the zero-shear plane-stress assumption and unverified finite-friction recurrence.
- The prompt explicitly prohibits unsupported PASS/SAFE/FIT FOR PURPOSE or operational-approval language based only on a finite solver result.
- Added source regression assertions for each required disclosure. No solver equation, numerical output, inherited notebook, or engineering acceptance criterion was changed.
- This update is application communication hardening only; it does not close the numerical/model-form blockers.
- Latest verified code/test checkpoint before the component diagnostic: **163 tests passed** in [GitHub Actions run 49408466164](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49408466164).
- The documentation and UI disclosure work did not execute Streamlit, call the LLM/API, run notebooks, or execute an engineering solver.
- **Application test status remains NOT READY.**


## Equilibrium residual diagnostic — component-level observability

- Extended `engineering_validation/equilibrium_residual_diagnostic.py` to return the normalized residual component vector and the zero-based index of the largest absolute normalized component when characteristic scales are explicitly supplied.
- The helper rejects normalized overflow rather than returning misleading infinite metrics.
- It still defaults to `REVIEW_REQUIRED`; no characteristic scales or acceptance tolerance are invented, and the helper is not wired into the inherited PDE solve.
- Regression tests cover component ordering, governing-index selection, missing-scale behavior, explicit tolerance behavior, and overflow rejection.
- This is diagnostic observability only. It does not set the physical force/moment scales, decide residual acceptance, or close the PDE equilibrium blocker.
- CI for the new helper/test commits is pending.
- **Application test status remains NOT READY.**


## Pipelay stress diagnostic numeric-range follow-up — 2026-12-15

- CI run [49409387562](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49409387562) exposed an incorrect overflow-test expectation: a von Mises result equal to `1e308` is still finite and representable, so it must not be rejected.
- Corrected the regression case to use finite axial/hoop components whose equivalent stress exceeds the floating-point range; retained a positive test that confirms `1e308` is accepted when the resulting equivalent stress is representable.
- Added deterministic property checks for positive homogeneity, simultaneous stress-sign reversal, shear-sign invariance, and bending-sign invariance.
- Test correction commit: `cee2b1f78d7ae4e9bd1296ff963600d11458c619`.
- The new commit's CI run has not yet been observed. Do not treat the failed predecessor run as a pass, and do not report this branch head as green until a successful workflow run is verified.
- No canonical solver equation, engineering result, or notebook was changed or executed.
- **Application test status remains NOT READY.**


## Pipelay stress numeric-range regression — verified follow-up

- Hardened the isolated plane-stress diagnostic to check the multiplication boundary before forming the equivalent-stress result, and to preflight same-sign axial-plus-bending surface stress before addition.
- The diagnostic continues to accept representable large finite results (including a result of `1e308`) and rejects cases whose combined/equivalent stress cannot be represented as a finite float.
- Added explicit regression assertions for the combined-surface-stress overflow path and equivalent-stress multiplier overflow path.
- Latest code/test branch head at this checkpoint: `6f9a45068b4e4bfa5affd9b9cbc4922b52b042e9`.
- GitHub Actions run [49410529728](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49410529728) completed successfully; the `unit-tests` job and all steps passed. The log confirms **169 tests passed**.
- This closes the numeric-range regression issue only. It does not validate inherited pressure assumptions, omitted stress components, design allowables, finite-friction recurrence, or the full pipelay solver.
- No canonical solver equation, engineering result, or notebook was changed or executed.
- **Application test status remains NOT READY.**


## Branch-head CI re-verification — 2026-12-15

- Verified the current documentation branch head `bf8eb73562baac1e225e6a9206094e2888896b64` directly against GitHub Actions push run [49411412980](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49411412980).
- The exact-head `unit-tests` job completed successfully; its log confirms **169 tests passed** (`Ran 169 tests`, `OK`). This resolves the earlier uncertainty about whether the documentation-only head had a CI run.
- The result is static/unit-test evidence only. It does not close any of the numerical/model-form blockers above and does not constitute a Streamlit runtime or controlled preview smoke test.
- **Application test status remains NOT READY.**


## Roller recurrence denominator conditioning diagnostic — 2026-12-15

- Added `engineering_validation/roller_denominator_diagnostic.py` and focused tests.
- For the inherited denominator (D=1-\mu\sin((\phi_1-\phi_2)/2)), the helper reports (D) and the algebraic reciprocal amplification (1/D), preserving the supplied angle order.
- It rejects non-finite inputs, negative friction coefficients, and non-positive/non-finite denominators. Positive small denominators are reported without inventing an arbitrary acceptance threshold.
- Tests cover zero-friction and zero-angle limits, finite amplification, reversed angle order, invalid inputs, and a positive near-singular denominator.
- This is a conditioning/observability diagnostic only. It does not validate the finite-friction law, contact mechanics, direction-of-travel sign convention, or the recurrence's physical derivation; it is not wired into the production solver.
- Latest branch head: `6467aaf45297cdc8036e7621a53c295037890c77`. CI for this new head is pending.
- **Application test status remains NOT READY.**



## Roller denominator diagnostic — corrected regression and exact-head CI verification (2026-12-15)

- Added an isolated diagnostic for the inherited static-pipelay roller recurrence denominator and reciprocal amplification. The helper preserves angle ordering, rejects non-finite inputs, negative friction coefficients, and non-positive denominators, and reports positive near-singular cases without inventing a conditioning threshold.
- The first near-singular regression input used a friction coefficient greater than one and therefore produced a negative denominator for the selected 90-degree half-angle. The helper correctly rejected it; the test setup was corrected to use a coefficient just below one, yielding a small positive denominator. No production solver equation was changed.
- Exact branch-head commit: `fd9098728913be14ed5bb96b33b2af3e5340c3fb`.
- GitHub Actions run [49412198156](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49412198156) completed successfully. The `unit-tests` job and all steps passed; its log confirms **177 tests passed** (`Ran 177 tests`, `OK`).
- This closes the regression/CI checkpoint for the denominator diagnostic only. It does not establish the physical validity of the finite-friction recurrence, contact mechanics, or sliding-direction convention.
- No inherited production solver equations or original notebooks were changed or executed. No GA optimization, numerical simulation, Streamlit runtime, or manual preview test was performed.
- **Application test status remains NOT READY.** Engineering model-form and acceptance blockers listed above remain open; final controlled preview smoke testing has not been performed.


## Vessel Euler-kinematics diagnostic input hardening (2026-12-15)

- The isolated `engineering_validation/pde_vessel_kinematics.py` diagnostics now reject non-finite Euler angles/rates and malformed vector lengths consistently across rotation construction, Euler-rate mapping, its analytic derivative, the skew operator, and finite-difference residual functions.
- Added regression coverage for NaN, infinity, and malformed vector inputs. This closes a diagnostic robustness gap where invalid values could otherwise propagate as NaN results rather than raise a clear validation error.
- No reviewed notebook equations, rotation conventions, solver state, physical coefficients, or engineering outputs were changed. The reviewed notebook remains unexecuted.
- Branch head containing this change: `6b4f23589a170b9b96e0705cebbaefd498cda325`.
- GitHub Actions run [49412947310](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49412947310) executed **178 tests**, with the test command reporting `OK`. Workflow cleanup was still completing when this note was prepared; the run's final overall conclusion must be checked separately.
- This diagnostic hardening does not establish external hydrodynamic frame/reference-point correctness, coefficient provenance, or engineering suitability.
- **Application test status remains NOT READY.** Model-form and acceptance items elsewhere in this register remain open; no Streamlit preview smoke test has been performed.

## Exact branch-head CI verification — 2026-12-15

- Exact branch head: `7fa04b91299aafd03f72a4cccd885bed53c11b15` (`docs: record vessel kinematics diagnostic hardening`).
- GitHub Actions push run [49413042342](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49413042342), run #385, completed with conclusion **success** on that exact SHA.
- The `unit-tests` job log confirms **178 tests passed** (`Ran 178 tests in 0.302s`, `OK`).
- This verifies the full current automated guardrail suite on the recorded branch head. It does not execute the Streamlit application, call an LLM/API, execute an engineering notebook, run an offshore solver, or validate unresolved physical model assumptions.
- The vessel Euler-kinematics diagnostic input-hardening change is included in the tested code ancestry; its documented limitation on external vessel frames/reference points and coefficient provenance remains.
- The open model-form and acceptance blockers above remain unresolved. No preview smoke test has been run.
- PR #1 remains draft/open/unmerged; `main` remains untouched.
- **Application test status remains NOT READY FOR USER APPLICATION TESTING.**

## Catenary diagnostic numerical-stability guard — 2026-12-15

- Hardened the isolated flexible-catenary diagnostic against cancellation in `sec(theta)-1`, unstable `tan(theta)` intermediates near a vertical tangent, malformed numeric inputs, and non-finite output.
- Uses the equivalent stable identities `1-cos(theta)=2 sin²(theta/2)` and `asinh(tan(theta))=log((1+sin(theta))/cos(theta))`; the physical catenary equations and inherited solver remain unchanged.
- Added regression cases for small-angle precision, near-vertical finite results, under-resolved angles, overflow, and malformed input.
- This is diagnostic numerical hardening only, not validation of the pipelay solver or its physical assumptions. No notebook, solver, GA optimization, or Streamlit runtime was executed.
- Changes are isolated on `audit/engineering-hardening`; PR #1 remains draft/unmerged and `main` is untouched.
- **Application test status remains NOT READY FOR USER APPLICATION TESTING** pending the model-form/acceptance blockers and final-head CI plus controlled preview smoke test.


## Pipelay preflight numeric-domain hardening and exact-head CI — 2026-12-15

- Hardened `engineering_validation/pipelay_guardrails.py` against finite-but-extreme inputs that overflow during derived geometry or pipe mass/buoyancy calculations. The preflight now rejects arithmetic/domain failures with a controlled validation issue rather than allowing an unhandled overflow to reach the canonical solver.
- `_finite` also handles integer-to-float overflow explicitly.
- Added regression tests for extreme finite geometry and an integer too large to convert to a finite float.
- Exact code/test branch head: `726a49b5a9fbb5ebc04cd2c0af1f0b89bb4b85aa`.
- GitHub Actions run [49413963010](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49413963010) completed successfully; the job log confirms **183 tests passed**.
- Added an equation-review note that decomposes the inherited finite-friction roller recurrence into its incoming-tension, arc-weight, friction-numerator, and angle-order-dependent denominator terms. Its zero-friction limit agrees with the independently checked frictionless arc increment, but that limiting identity does not establish the finite-friction contact law. The free-body derivation, normal reaction, sliding direction, and discretization remain unresolved; no solver equation was changed.
- The documentation update itself creates a newer branch head and therefore requires its own exact-head CI verification.
- No inherited solver or notebook was executed; no Streamlit runtime or manual application test was performed. **Application test status remains NOT READY.**

## Independent pipelay weight hand-check numeric-domain hardening — 2026-12-15

- The standalone section/mass/buoyancy hand-check previously converted inputs to float without handling conversion overflow and did not reject non-finite derived geometry, area, mass or weight values.
- It now rejects values that cannot be represented as finite floats and fails closed when finite inputs overflow during derived calculations.
- Regression coverage includes an integer too large for float conversion, finite dimensions whose squared area overflows, and finite density whose derived mass overflows.
- The ordinary documented reference case and its expected values remain unchanged.
- This is benchmark-input/output robustness only. It does not extend the benchmark into roller tension, touchdown geometry, stress, or design acceptance, and it does not alter the inherited solver.
- No notebook, numerical solver, GA, or Streamlit runtime was executed. Application status remains **NOT READY** pending the engineering/model-form dispositions listed above.

## Static pipelay annulus-area precision hardening — 2026-12-15

- The independent pipe/coating hand-check previously computed annulus areas by subtracting two squared diameters. For very thin walls/coatings on a comparatively large diameter, this can lose significant digits through cancellation.
- Replaced those equivalent expressions with factored identities: steel `π t (D-t)`, FBE `π t (D+t)`, and concrete `π t (D_outer+t)`. The normal reference case remains covered by its existing expected-value regression.
- Added a deliberately thin-wall/thin-coating regression that checks the small positive annulus areas remain representable instead of collapsing through subtraction cancellation.
- This is a numerical-stability improvement to the isolated benchmark only. It does not modify the canonical solver or establish any design allowable/model validity. No notebook, solver, GA, or Streamlit runtime was executed. Application status remains **NOT READY**.

## PDE equilibrium residual diagnostic numeric-range hardening — 2026-12-15

- The isolated mixed-unit residual diagnostic already rejected non-finite input components and non-finite normalized components, but finite components could still produce an infinite Euclidean norm through overflow.
- It now rejects non-finite raw and normalized L2/L-infinity norm results with explicit numeric-range errors instead of returning metrics containing infinity.
- Added regressions for raw L2 overflow and normalized L2 overflow even when each individual component remains finite.
- No physical residual scales, tolerances, solver wiring, or acceptance criteria were invented. Without source-approved characteristic scales and a justified tolerance, status remains REVIEW_REQUIRED. No PDE notebook or solver was executed; application remains NOT READY.


## PDE seabed-contact coordinate convention — disposition update

- Compared the reviewed notebook with Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, including the paper's reference frame, Eqs. 33 and 38, and Eq. 70.
- The notebook's vertical coordinate uses the opposite basis to the paper's positive vertical basis. Under `e3_paper = -e3_notebook`, its `k = -z + d0/2`, negative-z submerged restoring load, and negative-z contact reaction are sign-consistent with the paper's corresponding expressions. This resolves the apparent sign reversal only; the interpretation of `mp` as effective submerged mass per length should still be checked against upstream input construction.
- **Still open:** `f7` is only evaluated at the lower node and its contribution is excluded from both static and dynamic residuals. The source paper's seabed potential is integrated over the pipe domain. A finite laid/contacting length therefore needs distributed contact assembly; a suspended-span-only simplification needs an explicit model-scope statement and justification.
- No contact term was activated, no force equation or notebook was changed, and no notebook/runtime simulation was run.
- Application test status remains **NOT READY**.


## PDE submerged pipe-mass input — independent consistency evidence (2026-12-15)

- The reviewed notebook sets `mp=125.90 kg/m`, labels it “submerged pipe weight”, uses `mp*g` for gravity loading, and uses `mp` in distributed inertia terms. The dimensions indicate mass per unit length; the comment should not be read as a force.
- An isolated reference diagnostic compares this value with bare steel annular mass minus external displaced-water mass. For OD 0.762 m, ID 0.696 m, steel density assumed 7850 kg/m³, and notebook water density 1025 kg/m³, the reference is 125.84411210 kg/m versus the notebook 125.90 kg/m (about 0.0444% difference).
- This is numerical consistency evidence only. Upstream construction of `mp` is not present in the reviewed notebook excerpt; coatings, contents, marine growth, added mass, and the actual modeled pipe configuration remain to be reconciled. The diagnostic is isolated and not wired into the solver.
- Added seven focused tests. Exact latest recorded branch-head validation before this documentation reconciliation: commit `0b48f4fa81eb4a217d8af15ffa3ae2143001d4b9`, GitHub Actions run [49417809993](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49417809993), **196 tests passed**. This CI evidence is for the code/test head; any subsequent documentation-only commit must still receive exact-head CI verification.
- This does not close the PDE mass provenance, distributed seabed-contact, vessel static preload, or equilibrium-residual acceptance blockers. **Application test status remains NOT READY.**


## PDE distinction between structural inertia and submerged gravity — blocker (2026-12-15)

- The reviewed notebook uses the same `mp` in the gravity line load and in translational/rotational pipe inertia.
- The independent bare-pipe calculation suggests 125.90 kg/m may be net steel mass minus displaced water mass. If so, that is not automatically the structural inertial mass. If `mp` instead means structural mass, the gravity path appears to omit buoyancy unless another explicit term accounts for it.
- The model must document separate structural mass, displaced-water buoyancy, and hydrodynamic added mass (plus coating/content contributions where applicable). Do not substitute values or activate terms until the original pipe-property basis and governing formulation are traced.
- This additional mass/load-path issue keeps the PDE model open; no solver equation or notebook was modified or executed. **Application test status remains NOT READY.**


## PDE submerged-mass audit test precision correction — 2026-12-15

- The first strict-tolerance regression used an exact zero-difference assertion for a decimal reference value. Binary floating-point representation produced a tiny nonzero relative difference, so the assertion was too strict; the production diagnostic correctly returned REVIEW_REQUIRED at zero tolerance.
- The test now uses a 1e-12 relative tolerance and checks that the residual difference is below 1e-15, explicitly allowing representation roundoff without relaxing the one-percent physical comparison test.
- Latest code/test checkpoint: `5f7c2e3808581312046fe82118882d7ac469da1d`.
- GitHub Actions run [49418141608](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49418141608) completed successfully: **197 tests passed**.
- This verifies the isolated diagnostic and guardrail suite only. It does not resolve the PDE structural-mass/buoyancy partition, distributed seabed-contact weak form, static vessel preload scope, or approved mixed-unit equilibrium residual criteria. No notebook or solver was executed. **Application remains NOT READY for manual testing.**


## PDE submerged-mass tolerance-boundary regression — 2026-12-15

- Added a further regression for the inclusive acceptance boundary: when the configured relative tolerance equals the diagnostic's computed relative difference, the status must be MATCH.
- This supplements the roundoff-aware tight-tolerance test; it does not change the physical reference model or its default one-percent comparison.
- Latest code/test commit: `13b96f491e6473a6a5c837c3fa20e4be353700f2`. CI for this exact commit is pending; the preceding code/test checkpoint `5f7c2e3808581312046fe82118882d7ac469da1d` passed 197 tests in run [49418141608](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49418141608).
- Structural mass/buoyancy partition, distributed seabed-contact assembly, static vessel preload scope, and approved mixed-unit residual criteria remain unresolved. Application remains NOT READY for manual testing.


## Static pipelay friction direction — additional model-scope blocker (2026-12-15)

- The inherited solver hard-codes positive friction contributions in the three roller-arc `T2` evaluations and the firing-line top-tension term. `T2` preserves the supplied angle order in `1 - mu_roller*sin((phi1-phi2)/2)`; reversing the order changes the denominator.
- Neither the legacy solver signature nor the live tool schema has an explicit sliding/travel-direction input. The legacy source comment describes the tensioner requirement as recovery of pipe onboard, but the live tool description is generic offshore pipelay. This may represent a single assumed operating direction; the code alone does not establish that the same friction signs are valid for deployment and recovery.
- Required evidence: a source-backed free-body derivation for each contact segment, stated tangent/normal and roller-reaction conventions, explicit sliding direction, and an independently benchmarked reverse-direction case. Do not implement reverse operation by blindly negating `mu`.
- No inherited solver equation, result, or UI input was changed. The finite-friction law remains unverified. **Application test status remains NOT READY.**


## PDE pipe mass partition — source-level finding (2026-12-15)

The reviewed notebook uses the same mp = 125.90 kg/m in the pipe translational inertia block, in rotary inertia I1/I2/I3, and in the gravity line load mp*g. The source does not show a derivation of this constant from steel/coating/content mass and displaced water. The vessel's T.MA matrix is vessel added mass; it is not a separately identified pipe added-mass term.

The prior bare-pipe buoyancy consistency check is not sufficient to certify the mass basis. Structural inertia, static buoyancy, and hydrodynamic added mass must be separately documented and derived from the source mass-property schedule. This remains a blocker; no solver value or equation was changed.


### PDE pipe drag coordinate-frame blocker (2026-12-15)

- The reviewed PDE notebook stores pipe position/velocity in global components and uses `R @ e1` as the global pipe tangent, but evaluates anisotropic axial/transverse drag directly from global `dx,dy,dz` before rotating the resulting vector with `R`.
- This is not frame-objective for a generally inclined pipe unless the drag components are already local (which the source kinematics do not support). The correct frame sequence is relative global velocity -> pipe-local velocity via `R.T` -> anisotropic local drag -> global force via `R`.
- Added an isolated frame-consistent diagnostic helper and tests, including common-rotation covariance. It is not connected to the solver and does not choose drag coefficients or validate the complete Morison model.
- No inherited notebook or solver equation was changed or executed. Current frame convention, current-vector basis, drag coefficient provenance/sign, and pipe added mass still require source-backed confirmation. **Application remains NOT READY for manual testing.**


### PDE dynamic seabed-contact assembly blocker (2026-12-15)

- dynamic_func() evaluates the lower-node seabed penalty through fun7_2(...) and stores the vector in f7, but the dynamic acceleration residual excludes f7; the + f7 term is commented out.
- The candidate contact force therefore has no effect on the computed acceleration. The code also has no distributed contact assembly along a finite laid-pipe domain.
- Added a source regression test to prevent this behavior from becoming obscured. The test is diagnostic only; it does not recommend uncommenting f7 without a governing weak-form derivation.
- Need to establish suspended-span versus finite-laid-pipe scope, then derive boundary reaction/distributed contact, sign convention, nodal assembly, and energy checks. No solver equations changed; notebook remains unexecuted. **Application remains NOT READY for manual testing.**


## PDE pipe mass-property decomposition diagnostic — 2026-12-15

- Added `engineering_validation/pde_pipe_mass_properties.py` as an isolated parametric diagnostic. It separately reports steel structural mass, coating mass, contents mass, marine-growth mass, displaced-water mass, net submerged weight, concentric polar/diametral mass moments, and caller-supplied axial/transverse hydrodynamic added mass.
- The helper deliberately rejects partial internal filling because its eccentric fluid centroid and section inertia need a separate geometric treatment. It assumes concentric uniform layers and does not infer coating, contents, marine-growth, or added-mass coefficients.
- Added regression coverage for the bare-pipe dimensional reference, layer accounting, physical-mass invariance to added-mass coefficients, separate gravity scaling, invalid domains, and numeric overflow.
- This provides a transparent input schedule for future engineering review; it does not establish the actual pipe specification, validate hydrodynamic coefficients, or connect any new mass term to the PDE solver. The inherited `mp=125.90 kg/m` remains unchanged and its provenance remains unverified. Notebook remains unexecuted. **Application test status remains NOT READY.**


### PDE inherited pipe-mass parameter compatibility check — 2026-12-15

- The reviewed notebook declares `mp = 125.90 kg/m` with the comment “submerged pipe weight”, then uses the same scalar in translational inertia, rotary inertia, and gravitational loading.
- An independent *illustrative bare-pipe* case using OD 0.762 m, ID 0.696 m, steel density 7,850 kg/m³, and seawater density 1,025 kg/m³ gives steel mass 593.2818 kg/m, displaced-water mass 467.4376 kg/m, and net submerged mass 125.8441 kg/m.
- The inherited 125.90 kg/m is within 0.0445% of that illustrative net submerged mass, but is not close to the bare steel structural mass. This is a strong numerical compatibility clue that `mp` may represent net submerged mass, not evidence of the actual pipe schedule or parameter provenance.
- Added `compare_inherited_mass_parameter()` to report candidate relative errors and flag the specific risk of a net submerged scalar being reused as inertial mass. Its output remains `REVIEW_REQUIRED`; it does not choose a correction or feed the solver.
- If the inherited value is indeed net submerged mass, using it as translational and rotary inertia would conflate gravity/buoyancy with material inertia. The notebook's explicit `I1`/`I2` formulas also derive rotary inertia from this same `mp`. Resolve against certified pipe dimensions, steel/coating/contents schedule, displaced volume, rotary mass moments, and any hydrodynamic added-mass model before modifying equations.
- No solver values/equations changed; notebook remains unexecuted. **Application remains NOT READY for manual testing.**


### PDE anisotropic drag reference correction — 2026-12-15

The isolated drag reference helper now reproduces the inherited combined transverse-speed law and is integrated into the reviewed notebook copy using the source paper's frame convention. Jensen et al. (2010), DOI `10.1016/j.oceaneng.2009.12.009`, Eqs. (34)–(36), defines spatial current subtraction followed by transformation of relative velocity into the pipe-local frame. The reviewed copy now performs that operation and removes the former duplicate rotation in the two element drag assemblers. Inherited coefficients, geometry, density, and force sign path are retained. This assumes the three current inputs are spatial-frame components; confirm their provenance before nonzero-current production use. The original notebook is untouched and the reviewed notebook has not been executed. This closes the specific drag-frame implementation finding, but not coefficient provenance, full Morison validation, pipe added-mass partition, or the independent seabed-contact and mass-property blockers. **NOT READY** status is unchanged.


### PDE seabed contact assembly — strengthened blocker — 2026-12-15

Jensen et al. (2010), Eq. (38), defines a nonlinear spring acting on pipe sections in contact with the seabed. Its Galerkin weak form, Eq. (97), includes the distributed contact contribution inside the spatial integral over the pipe domain. The reviewed notebook defines `fun7_1`/`fun7_2`, but evaluates only `fun7_2` at node 0; interior `f7` entries are zero. Both the static and dynamic assembled residuals explicitly comment out `+ f7`. Thus the contact spring is not active in either residual. This is a confirmed source-code/weak-form difference. It does not establish whether the actual modeled configuration has a finite contact interval; do not add the term until the domain, contact interpolation, sign, and reference-state treatment are derived. New source-guard tests document the omission. Notebook remains unexecuted. **NOT READY**.


### PDE inherited rotary inertia — additional mass-model audit — 2026-12-15

The notebook's `I1` and `I2` expressions correspond to polar and diametral moments of a homogeneous annular line-mass distribution. The formulas are geometrically consistent under that assumption, but they reuse the unresolved `mp=125.90 kg/m`. A new independent diagnostic compares them with layer-resolved moments from a supplied concentric material schedule, including steel, coating, contents, and marine growth. New tests cover bare-pipe and multilayer cases plus invalid inputs. The diagnostic is not connected to the solver and returns `REVIEW_REQUIRED`; no inertia, buoyancy, gravity, or added-mass equation has been changed. Certified material schedule and actual content state remain required. **NOT READY**.


### Rotary mass-property regression checkpoint — 2026-12-15

The inherited PDE rotary-inertia expressions were compared with layer-resolved concentric section moments using an isolated diagnostic. Source guards preserve the inherited `mp=125.90 kg/m`, gravity use, and `I1/I2/I3` formulas while asserting that the diagnostic is not wired into the solver. The initial CI run exposed a literal escaped-newline syntax error in the new geometry output fields; that defect was corrected. Final GitHub Actions run [49424647474](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49424647474) passed **231 tests** on commit `cc0c803849d2af1c62467fe43a54f285738a53fe`. This is unit/source-guard validation only. Certified pipe schedule, contents state, coating/marine-growth distribution, and pipe added-mass coefficients remain unverified. No notebook execution or Streamlit test was performed. **NOT READY**.

### PDE mass-role finding — critical model-form review — 2026-12-15

Jensen et al. (2010), Eq. (28), uses physical pipe mass per unit length in translational inertia; Eq. (33) separately accounts for buoyancy through (m_P - rho_w A)g. In the reviewed notebook, mp=125.90 kg/m is labelled “submerged pipe weight” and reused in both inertia and gravity. For OD 0.762 m / ID 0.696 m, a bare-steel reference check (7850 kg/m3; seawater 1025 kg/m3) gives 593.2818 kg/m steel mass and 467.4376 kg/m displaced water, hence 125.8441 kg/m net submerged mass. The inherited value is within 0.0445% of net submerged mass, while the physical steel mass is about 4.71 times larger. This is a strong source-backed indication that a net submerged quantity is reused in the inertial term. Do not change the solver until certified pipe schedule, contents/coating state, and intended mp semantics are confirmed. New source/quantitative tests document the mismatch. No notebook execution or manual app test. NOT READY.

The same Jensen paper explicitly permits neglecting pipe added mass for its low-velocity application (Sec. 2.5.2, Eqs. 34–36). Therefore the lack of a pipe added-mass term is not classified as an independent defect in the baseline reference formulation; suitability of that simplification for this application's intended operating envelope remains to be confirmed.
