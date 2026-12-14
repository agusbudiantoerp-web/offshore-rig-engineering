# Deep Numerical Solver and Offshore Structural Notebook Audit

**Target branch:** `audit/engineering-hardening`  
**Source baseline:** inherited Ocean Intella notebooks and Python solver  
**Review date:** 2026-12-14  
**Status:** static review with isolated reviewed copies; reviewed notebooks have NOT been executed.

## Scope

This pass reviews the static pipelay numerical path and the offshore structural notebooks:
- `ocean_intella/pipelay_profile_optimization/static_pipelay.py`
- `ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py`
- `ocean_intella/offshore_platforms/fixed_leg_platform.ipynb`
- `ocean_intella/offshore_platforms/monopod.ipynb`
- `ocean_intella/offshore_platforms/three_legged_jackup_rig.ipynb`

Original solver and notebooks are preserved unchanged. Corrected copies are stored under `engineering_validation/reviewed_notebooks/`. Notebook outputs and execution counts are cleared in the reviewed copies to prevent stale output from being mistaken for results.

## Findings and treatment

| ID | Severity | File | Finding | Treatment |
|---|---|---|---|---|
| NS-001 | High | `static_pipelay.py` | Geometry uses square-root and inverse-trigonometric domains; tension equations can become singular for invalid geometry. | Existing guardrail layer rejects non-finite inputs and invalid geometry before calling the unchanged solver. |
| NS-002 | High | `static_pipelay.py` | Returned force is `Ttens/1000`, which is kN when internal force is N; legacy variable name says tonne-force. | The adapter exposes the raw value as kN and also provides an explicit, separate kN-to-tonne-force conversion using standard gravity. The raw legacy return value is not silently altered. |
| NS-003 | High | `static_pipelay.py` | Stress/tension equations have no independent equation-level benchmark; sign conventions and pressure/bending combinations are not independently established. | No formula rewrite. Independent hand calculation and code-basis review remain open. |
| NS-004 | Medium | `pipelay_profile_ga_optimization.py` | GA maps NaN tension to a fixed value but does not comprehensively reject infinities or non-finite stress ratios; fixed penalty can allow infeasible candidates to be ranked ambiguously. | An isolated fitness contract now rejects non-finite/negative solver results and applies a finite penalty to infeasible stress ratios. It is not wired into the inherited GA entry point; the original objective remains unchanged and optimizer results remain unqualified. |
| NS-005 | Medium | `pipelay_profile_ga_optimization.py` | DEAP creator classes are registered at module import and can conflict on repeated notebook reloads. | Record as software robustness issue; not changed in this pass to avoid unrelated solver refactoring. |
| OS-001 | High | `fixed_leg_platform.ipynb` | A deck point-load term used a fixed time value of 0.2 s inside a time-history loop, while the distributed wave load uses the current loop time. | Reviewed copy uses current time `t_`. Original retained. |
| OS-002 | Medium | `fixed_leg_platform.ipynb` | Modal response uses hard-coded undamped/damped frequencies that do not exactly follow the calculated eigenfrequencies and damping ratios. | Reviewed copy derives `omega_d = omega_n*sqrt(1-zeta^2)` from calculated eigenfrequencies. Requires benchmark before accepting output. |
| OS-003 | Low | `fixed_leg_platform.ipynb` | Modal matrix assembly duplicates first mode vector: `x1.hstack(x1,x2)`. | Reviewed copy uses `x1.hstack(x2)`. The variable is not used downstream in the current notebook, so no output effect is asserted. |
| OS-004 | Medium | `three_legged_jackup_rig.ipynb` | The significant height is used only in the empirical `B=3.11/Hs²` parameterization, whose coefficient is calibrated with Hs in metres; this unit basis was implicit while the response model otherwise uses imperial units. | Reviewed copy names the input `Hs_m` and keeps the calibrated metre basis explicit. The spectrum output remains in imperial units through `g` in ft/s². Original retained. |
| OS-005 | High | `three_legged_jackup_rig.ipynb` | `rho_g=64.3 lb/ft³` is weight density, but Morison inertia coefficient requires mass density in slug/ft³. Direct use omits division by `g`. | Reviewed copy uses `rho_g/g` in the inertia coefficient. Original retained. |
| OS-006 | Medium | `three_legged_jackup_rig.ipynb` | Spectral integration is truncated to 0.16–1.6 rad/s without a reported tail-convergence study. | Open; integration range must be varied and tail contribution reported. |
| OS-007 | High | `monopod.ipynb` | The notebook asserts stability from real/positive roots without establishing that the generalized-coordinate matrices and frequency-dependent soil stiffness form a physically valid conservative/damped system. The stiffness functions depend on frequency, but the assembled matrix evaluates both at fixed `1.24` before solving for two eigenvalues; this is not a self-consistent frequency-dependent eigenproblem unless the fixed-frequency approximation is justified. The notebook also overwrites the `solutions` variable (the eigenvalue-root list) with the modal equation vector, then uses hard-coded `omega1`, `omega2` in the eigenvector ratio substitutions. This breaks the intended root-to-mode association. Matrix symmetry, generalized-coordinate scaling, and dimensional consistency need derivation. | Reviewed copy removes the unsupported stability claim, substitutes the matching calculated eigenvalue in each eigenvector equation, and adds symbolic eigenpair residual expressions. Matrix formulation and soil impedance remain unverified. |

## Important engineering notes

1. These are static code findings. They do not establish that any legacy model is physically correct.
2. The jack-up notebook is a simplified single-leg stochastic response illustration, not a full jack-up assessment. It does not cover preload, spudcan/soil interaction, leg buckling, chord/brace checks, air gap, wave/current load combinations, punch-through, fatigue, or site-specific acceptance.
3. The fixed-leg notebook uses a simplified two-degree-of-freedom modal response model. The modal force projection, hydrodynamic loading, boundary conditions and response combination need independent derivation.
4. The monopod notebook's stability conclusion must not be relied upon until the generalized-coordinate equations and frequency-dependent soil impedance are verified.
5. The static pipelay solver's stress equations and friction/tension recurrence remain unchanged pending hand calculations and benchmark cases.
6. No reviewed notebook is marked executed or validated. Existing notebook outputs were cleared in reviewed copies.

## Validation gates still open

- Execute reviewed copies in a pinned environment and compare against source outputs.
- Independent dimensional derivation for every force, moment, stress, damping and spectral term.
- Modal residual checks: `||K phi - omega² M phi||`, mass orthogonality and mode normalization.
- Time-step sensitivity for transient integration and frequency-band sensitivity for spectral integration.
- Benchmark against hand calculations and an independent recognized solver/reference.
- Qualified engineering review and project-specific design basis/class requirements.

**Disposition:** preliminary research only — not for design, fabrication, marine operation, or certification.

## Additional deep-review findings

### Static pipelay guardrail parity
The legacy solver explicitly uses `Pi = 3.14` for pipe/coating areas and displaced volume. The pre-flight buoyancy guard originally used full-precision `math.pi`, creating a small but avoidable difference between the pre-flight submerged-weight boundary and the unchanged solver. The guardrail now uses the legacy constant for this check so boundary decisions match the legacy arithmetic. This is a parity correction, not a change to the solver's physical model.

### Monopod reviewed copy
A third isolated copy, `reviewed_notebooks/monopod_reviewed.ipynb`, is added. It:
- removes the unsupported statement that positive roots alone prove structural stability;
- substitutes the calculated generalized eigenvalues, rather than hard-coded frequency values, when solving for each mode-shape ratio;
- adds symbolic eigenpair residual expressions as an algebraic diagnostic;
- clears all notebook outputs and execution counters.

The residual diagnostic only checks internal algebraic consistency for the fixed assembled matrices. It does not prove that the mass/stiffness matrices, coordinate scaling, frequency-dependent soil impedance, boundary conditions, or physical stability model are correct. The frequency-dependent eigenproblem remains open and has not been reformulated without a verified source derivation. The original notebook remains unchanged and the reviewed copy has not been executed.


### Davit lifting procedure — reviewed copy
A separate `reviewed_notebooks/davit_lift_v2_reviewed.ipynb` adds static input preflight checks before the BVP solve: finite inputs and derived section properties, valid pipe geometry/material data, positive stiffness and weight, consistent davit/sheave/spacing/share array lengths, positive clamp spacing, non-negative shares summing to unity, and valid optional capacity limits. The original notebook is unchanged. Cable/sheave coincidence, positive segment lengths throughout every solved state, BVP residual convergence, stress sign interpretation, and restraint/soil interaction still need dedicated checks and independent verification. The reviewed notebook has not been executed.

### Tandem two-vessel lifting — reviewed copy
A separate `reviewed_notebooks/tandem_lift_two_vessels_reviewed.ipynb` rejects singular load shares (`share=0` or `share=1`), rope inclinations with a zero/negative vertical direction cosine, non-finite yaw/geometry, and invalid load-COG vectors before constructing the two-vessel case. This directly guards the `ex*share/(1-share)` eye-spacing expression and the rope-tension division by the vertical direction cosine. The original notebook is unchanged. Hydrodynamic interaction, coupled vessel response, rope elasticity/slack/snap loads, station-keeping dynamics, and passivity of the fitted radiation model remain unverified as already disclosed by the notebook. The reviewed notebook has not been executed.

### Pipelay profile adapter parity
The new isolated profile guardrail also uses the inherited `Pi=3.14` in its submerged-weight preflight to avoid a boundary mismatch with the unchanged solver. Its result adapter calls the legacy first output `tension_kN`; it does not silently reinterpret it as tonne-force. The existing `pipelay_guardrails.normalize_legacy_tension_kN` remains the explicit conversion path when tonne-force is needed. The isolated GA fitness helper is a regression-tested contract, not a modification of the inherited GA optimizer.
