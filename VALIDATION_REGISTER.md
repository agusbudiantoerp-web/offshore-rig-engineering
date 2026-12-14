# Engineering Validation Register

| ID | Validation item | Current state | Evidence required to close |
|---|---|---|---|
| VR-001 | Python syntax/import checks for legacy modules | Not run in this environment | Reproducible environment and import test |
| VR-002 | Static pipelay input domain checks | Implemented; unit tests added | Run CI and local test suite |
| VR-003 | Static pipelay force-unit labelling | Issue identified; conversion utility added | Compare legacy force output against hand calculation and source equations |
| VR-004 | Static pipelay solver numerical regression | Not verified | Frozen reference cases with inputs, outputs, tolerances, and independent reviewer |
| VR-005 | Stress equations and sign conventions | Not verified | Equation-by-equation derivation and benchmark against recognized engineering references |
| VR-006 | GA constraint enforcement and repeatability | Not verified | Finite-value handling, seed/repeatability tests, independent constraint evaluation |
| VR-007 | Jack-up / fixed-platform examples | Not verified | Reconstructed unit-consistent models and benchmark cases |
| VR-008 | Lifting / tandem lifting notebooks | Not verified | Load path, rigging geometry, dynamic factors, and independent calculation checks |
| VR-009 | Drilling-rig structural scope | Not implemented/verified | Defined rig configuration, design basis, load cases, applicable codes, and structural model |
| VR-010 | Standards / class compliance | Not verified | Project design basis and review by qualified engineer/class authority |

## Status definitions

- **Implemented:** software control or test exists.
- **Passed:** test was executed and passed with recorded evidence.
- **Not verified:** source exists, but no adequate numerical/independent evidence exists.
- **Not applicable:** explicitly justified for the defined project scope.

A passing unit test is not equivalent to engineering validation or certification.

## Latest audit update — 2026-12-14

- Static pipelay guardrail tests: **12 test cases in this suite passed in CI**, including non-finite inputs, geometry limits, positive water depth, positive lay-off horizontal tension, and force-unit labelling.
- Reviewed notebook source tests: **2 test cases passed in CI**, checking the fixed-leg time/modal patches, jack-up spectrum unit basis, density conversion, and cleared stale outputs.
- Combined CI suite: **14 tests passed** on branch head `991152843eeef07f90f6f08c2eda758e42c3dc8b`.
- Fixed-leg and jack-up reviewed notebook copies: **static patch checks passed; notebooks not executed**.
- Original inherited solver and notebooks: unchanged.

The above CI tests verify guardrail logic and source patch presence. They do **not** close VR-003, VR-004, VR-005, VR-006, VR-007, VR-008, or VR-010. Independent engineering benchmarks, equation derivations, convergence studies, and qualified review remain required.

## Additional static review — 2026-12-14

- Monopod reviewed copy added with matching calculated-root substitution for mode-shape ratios, an explicit warning that stability is unverified, and symbolic eigenpair residual expressions. Not executed.
- Static pipelay pre-flight buoyancy arithmetic aligned to legacy `Pi=3.14` to avoid pre-flight/solver boundary drift.
- New regression tests added in `tests/test_deep_audit.py` for monopod review controls and legacy arithmetic parity.
- No original Ocean Intella solver or notebook was modified.

- Monopod static-review follow-up identified and corrected a variable-overwrite defect in the reviewed copy: the eigenvalue root list had been reused for the modal equation vector. The reviewed copy now keeps `eigenvalue_roots` and `mode_equations` separate and uses matching roots for mode ratios and residual expressions. Original notebook remains unchanged.
