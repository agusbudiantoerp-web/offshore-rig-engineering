# Offshore Rig Engineering — Initial Code Audit

**Audit target:** inherited Ocean Intella source in this repository  
**Audit branch:** `audit/engineering-hardening`  
**Audit type:** static source review plus new pre-flight guardrail tests  
**Status:** preliminary; not a design approval, independent code verification, or class/flag acceptance.

## Executive summary

The inherited project is primarily a research codebase for offshore pipelay statics/dynamics, selected lifting studies, and simplified offshore-platform response examples. It is not a complete offshore drilling-rig design, structural integrity, jack-up site assessment, or certification package. The platform notebook named `three_legged_jackup_rig.ipynb` is a simplified single-leg response calculation and must not be represented as a complete jack-up assessment.

The first code review identified material risks in the legacy static pipelay path. A separate validation guardrail layer and unit tests have been added without rewriting the inherited solver. The legacy solver remains unchanged so the audit trail and upstream comparison are preserved.

## Findings

| ID | Severity | File / area | Finding | Required treatment |
|---|---|---|---|---|
| OI-001 | High | `static_pipelay.py` | Geometry uses `sqrt`, `arcsin`, and `arccos` without explicit domain validation. Invalid inputs can raise exceptions or produce NaN. | New pre-flight geometry checks added; keep regression cases and add solver-level tests. |
| OI-002 | High | `static_pipelay.py` | Output variable `Ttens_tonnef` is calculated as `Ttens / 1000`. Since the force path is in N, this is kN, not tonne-force. | New adapter utility labels the legacy result kN and converts to tonne-force using standard gravity. Do not change legacy function silently. |
| OI-003 | High | `static_pipelay.py` | Formula uses `RTD = H/Wsub`; zero/negative submerged weight can cause division by zero or invalid physical state. | Guardrail calculates submerged mass per unit length and rejects non-positive values. Model assumptions still require engineering review. |
| OI-004 | High | `static_pipelay.py` | No general finite-value, positivity, wall-thickness, chord, or friction-denominator checks. | Input validation module and unit tests added. |
| OI-005 | Medium | `pipelay_profile_ga_optimization.py` | Inherited optimizer handles NaN tension only; infinite values and non-finite stress ratios can pass through comparison logic. | An isolated finite-result/fitness contract is added, but it is not wired into the inherited GA entry point. Optimizer remains unqualified. |
| OI-006 | Medium | `pipelay_profile_ga_optimization.py` | DEAP creator classes are created at import time; repeated imports/reloads in notebooks can raise duplicate creator warnings/errors. | Move class registration behind idempotent setup or use unique guarded registration. |
| OI-007 | High | `pipelay_profile_ga_optimization.py` | Objective minimizes tension with hard-coded pipe/environment values and fixed stress thresholds; no documented design code, load-case envelope, uncertainty, or independent constraint validation. | Treat as exploratory optimization only; externalize inputs and validate all constraints independently. |
| OI-008 | High | `quacking_dolphin/logic.py` | LLM tool schema declares most engineering quantities as integers although physical inputs can be fractional. | Change to finite constrained floats in a reviewed API revision. |
| OI-009 | High | `quacking_dolphin/app.py` | `prompt` is created only when chat input is present but agent invocation is outside that conditional block; first render can reference an undefined variable. | Fix UI control flow and add app smoke tests before deployment. |
| OI-010 | Medium | `offshore_platforms/three_legged_jackup_rig.ipynb` | Empirical wave-height coefficient has a calibrated metre basis while the response model otherwise uses imperial units. | Reviewed copy explicitly names `Hs_m` and retains the metre-calibrated coefficient; full model unit audit remains open. |
| OI-011 | High | `offshore_platforms/fixed_leg_platform.ipynb` | Point-load time-history and modal frequency derivation were inconsistent in the inherited notebook. | Reviewed copy uses current loop time and derives damped frequencies from calculated modes; modal load projection and physical model remain unverified. |
| OI-012 | High | Entire repository | No top-level dependency lock/requirements manifest or automated test suite was found in the repository tree at audit time. | A development requirements file and CI regression suite now exist; this does not establish numerical validation or a fully pinned runtime environment. |

## Scope and engineering limitations

1. The new checks are pre-flight software guardrails; they do not prove the legacy equations are correct.
2. No claim is made that the inherited notebooks comply with API, ISO, DNV, ABS, or other class/industry standards.
3. No independent benchmark dataset, hand calculation pack, convergence study, mesh/time-step study, or class-approved comparison has yet been supplied.
4. No drilling derrick, substructure, drill floor, BOP handling, riser tensioner, marine riser, preload, punch-through, air gap, leg penetration, spudcan/soil interaction, or site-specific jack-up assessment has been verified.
5. Outputs must remain marked **RESEARCH / PRELIMINARY — NOT FOR DESIGN OR OPERATIONS** until the validation register is closed by competent independent engineering review.

## Change control

The inherited calculation source files are intentionally unchanged in this audit commit. New checks live in `engineering_validation/`; automated tests live in `tests/`. Findings are recorded here so the source author’s original work remains distinguishable from the audit layer.


## Expanded numerical and notebook audit — 2026-12-14

| ID | Severity | File / area | Finding | Treatment / disposition |
|---|---|---|---|---|
| OI-013 | High | Malahy 2-D/3-D pipelay notebooks | Integrator rounded `t_end/dt` and could return a truncated history after Newton failure without a completion flag. | Reviewed copies use a shortened final step, explicit completion/failure metadata, and pipe/mesh preflight. Not executed. |
| OI-014 | Medium | A&R pipelay notebook | Continuation step growth can exceed `dp_max` after a successful recovery step. | Reviewed copy caps step growth and validates continuation/mesh/contact inputs. Not executed. |
| OI-015 | Medium | OTEC cold-water pipe notebook | Time horizon rounded to a constant-step count; finite-window response screen was described as stability. | Reviewed copy reaches exact requested final time with a variable last step, adds domain checks, and labels the result as a finite-window screen rather than a stability proof. Not executed. |
| OI-016 | High | PDE 3-D pipelay notebook | Static root and dynamic integration results were consumed without checking solver success, finite state, or requested final time. | Reviewed copy enforces solver completion/finiteness/final-time checks. Not executed. |
| OI-017 | Critical / open | PDE 3-D pipelay notebook | Seabed contact term `f7` is assembled but commented out of static and dynamic residuals; static vessel restoring term `g_eta` is commented out while dynamic equation includes it. | Recorded as unresolved load-path/model-form issues. No force-balance change without derivation and independent equilibrium verification. |
| OI-018 | High | Davit and tandem lifting notebooks | Inputs permit inconsistent davit arrays/load shares and singular two-vessel share/rope geometry to reach solver expressions. | Reviewed copies add static preflight for array, geometry, share and capacity domains. No lift result validated. |
| OI-019 | High | Monopod notebook | Eigenvalue root variable was overwritten by modal equations; positive roots alone were asserted to prove stability despite frequency-dependent soil stiffness. | Reviewed copy separates roots/equations, adds symbolic residuals, and removes unsupported stability claim. Physical eigenproblem remains open. |
| OI-020 | High | Static pipelay GA | Legacy tension output name implies tonne-force although value is kN; objective does not comprehensively reject non-finite results. | Isolated adapter labels kN and tests finite fitness handling; inherited GA remains unchanged and is not integrated with the adapter. |

## Current automated evidence

Latest GitHub Actions: [40 regression tests passed](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49276608517). This includes monopod static checks, reviewed GA elitism preconditions, and idempotent DEAP registration assertions. The suite does not execute notebooks or validate engineering outputs.

All reviewed notebooks are separate copies under `engineering_validation/reviewed_notebooks/`. Inherited notebooks and solver source files remain unchanged. PR remains draft/unmerged.

| OI-021 | High | Robotic S-lay 2-D / stinger notebooks | Static `fsolve` and dynamic `solve_ivp` results were consumed without success/finiteness/final-time checks. | Reviewed copies add mandatory checks; stinger continuation checks each intermediate solve. Not executed. |
| OI-022 | High | Robotic S-lay 2-D / stinger notebooks | Adaptive `solve_ivp` output uses non-uniform times, but post-processing estimated one scalar `dt=max_t/n_samples` for all velocity differences. | Reviewed copies use interval-specific `np.diff(t_)` for acceleration reconstruction. Original notebooks unchanged. |


| OI-023 | High | Single-vessel tandem-lift notebook | Coupled/post-release integration and radiation-fit results were consumed without mandatory convergence/finiteness checks; the passivity diagnostic used a min/max ratio that does not establish non-negative damping. | Reviewed copy checks solver success/final time/finiteness, requires finite successful radiation fits, and reports sampled-frequency non-negativity separately. Not executed; continuous-frequency passivity remains unproven. |


## Coverage checkpoint

The repository tree contains 13 inherited offshore-engineering notebooks. A separate reviewed copy now exists for each of them under `engineering_validation/reviewed_notebooks/`. The original notebooks and numerical solver source remain unchanged. This completes the first-pass static inventory, not the engineering validation programme.


| OI-024 | High | Static pipelay / GA | Static solver divides force in newtons by 1,000 (kN) but names the result `Ttens_tonnef`; GA treats that kN value as tonne-force. Its NaN-only fallback also fails to reject infinite tension or non-finite stress ratios. | Isolated reviewed GA routes through validated adapter, converts kN to tonne-force, rejects non-finite/infeasible results, and refuses an all-infeasible best candidate. Original files unchanged; GA not executed. |


| OI-025 | High | Reviewed monopod notebook | Stale `solutions[0]` / `solutions[1]` references would raise `NameError`; an unsupported sign assertion inferred clockwise rotation without an explicit coordinate convention. | Reviewed copy removes stale references and direction assertion; adds static regression tests. Original notebook unchanged; reviewed copy remains unexecuted. |


| OI-026 | Medium | Inherited DEAP elitism helper | Missing `halloffame` is dereferenced before its required-argument check; fitness-map cardinality mismatch is silently truncated by `zip`. | Isolated reviewed helper validates required inputs and evaluation-result cardinality; reviewed GA uses it. Inherited helper unchanged; optimizer not executed. |


| OI-027 | Medium | Inherited DEAP GA module | Unconditional module-level `creator.create` calls can overwrite process-global class registrations on reload. | Reviewed GA registers classes idempotently and rejects incompatible existing definitions. Original GA unchanged; optimization not executed. |


| OI-028 | Medium | Quacking Dolphin tool input schema | Most numeric fields are typed as integers although the solver/GA accept fractional dimensions and material inputs. | Added isolated Pydantic v2 reviewed schema using finite real-valued fields and existing geometric preflight. Not wired into production tool; original schema unchanged. |
| OI-029 | High | Static pipelay GA stress filter | Inherited lower touchdown ratio cutoff 0.3 has no cited design basis and can exclude lower-stress candidates; source does not distinguish search preference from code allowable. | Reviewed copy preserves numerical behavior but labels 0.3/0.6/0.9 as legacy search filters, not design acceptance criteria. Requires project code/design-basis confirmation. |


| OI-030 | Medium | Static pipelay section-weight subproblem | Existing solver had no independent reference case for coating areas, mass per unit length and buoyancy. | Added independent hand-check module and regression values for a fractional pipe/coating case. This validates only section weight/buoyancy arithmetic, not tension/stress equations or the full pipelay model. |
