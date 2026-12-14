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
| NS-002 | High | `static_pipelay.py` | Returned force is `Ttens/1000`, which is kN when internal force is N; legacy variable name says tonne-force. | Adapter labels kN and converts to tonne-force using standard gravity. Original return value is not silently altered. |
| NS-003 | High | `static_pipelay.py` | Stress/tension equations have no independent equation-level benchmark; sign conventions and pressure/bending combinations are not independently established. | No formula rewrite. Independent hand calculation and code-basis review remain open. |
| NS-004 | Medium | `pipelay_profile_ga_optimization.py` | GA maps NaN tension to a fixed value but does not comprehensively reject infinities or non-finite stress ratios; fixed penalty can allow infeasible candidates to be ranked ambiguously. | Record as unresolved. Do not use optimizer result as a design optimum until explicit feasibility and independent constraint checks are implemented. |
| NS-005 | Medium | `pipelay_profile_ga_optimization.py` | DEAP creator classes are registered at module import and can conflict on repeated notebook reloads. | Record as software robustness issue; not changed in this pass to avoid unrelated solver refactoring. |
| OS-001 | High | `fixed_leg_platform.ipynb` | A deck point-load term used a fixed time value of 0.2 s inside a time-history loop, while the distributed wave load uses the current loop time. | Reviewed copy uses current time `t_`. Original retained. |
| OS-002 | Medium | `fixed_leg_platform.ipynb` | Modal response uses hard-coded undamped/damped frequencies that do not exactly follow the calculated eigenfrequencies and damping ratios. | Reviewed copy derives `omega_d = omega_n*sqrt(1-zeta^2)` from calculated eigenfrequencies. Requires benchmark before accepting output. |
| OS-003 | Low | `fixed_leg_platform.ipynb` | Modal matrix assembly duplicates first mode vector: `x1.hstack(x1,x2)`. | Reviewed copy uses `x1.hstack(x2)`. The variable is not used downstream in the current notebook, so no output effect is asserted. |
| OS-004 | Medium | `three_legged_jackup_rig.ipynb` | The significant height is used only in the empirical `B=3.11/Hs²` parameterization, whose coefficient is calibrated with Hs in metres; this unit basis was implicit while the response model otherwise uses imperial units. | Reviewed copy names the input `Hs_m` and keeps the calibrated metre basis explicit. The spectrum output remains in imperial units through `g` in ft/s². Original retained. |
| OS-005 | High | `three_legged_jackup_rig.ipynb` | `rho_g=64.3 lb/ft³` is weight density, but Morison inertia coefficient requires mass density in slug/ft³. Direct use omits division by `g`. | Reviewed copy uses `rho_g/g` in the inertia coefficient. Original retained. |
| OS-006 | Medium | `three_legged_jackup_rig.ipynb` | Spectral integration is truncated to 0.16–1.6 rad/s without a reported tail-convergence study. | Open; integration range must be varied and tail contribution reported. |
| OS-007 | High | `monopod.ipynb` | Positive generalized eigenvalues alone are used to assert stability; soil stiffness frequency dependence, matrix symmetry/coordinate definition and damping assumptions are not independently justified. | No stability claim accepted. Requires derivation and independent model verification. |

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
