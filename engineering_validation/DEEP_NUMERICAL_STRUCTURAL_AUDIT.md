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
- `experiments/nonlinear_pipelay/malahy_pipelay_v3.ipynb`
- `experiments/nonlinear_pipelay/malahy_pipelay_3D_v2.ipynb`
- `experiments/davit_lift/davit_lift_v2.ipynb`
- `experiments/tandem_lift/tandem_lift_loss_of_load.ipynb`
- `experiments/tandem_lift/tandem_lift_loss_of_load_two_vessels.ipynb`
- `experiments/A&R/pipelay_initiation_AR_2d.ipynb`
- `ocean_intella/OTEC_pipe/otec_v3d3_61m_corrected.ipynb`
- `ocean_intella/PDE_pipe/pde_pipe_v33c.ipynb`
- `ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb`
- `ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb`

Original solver and notebooks are preserved unchanged. Corrected copies are stored under `engineering_validation/reviewed_notebooks/`. Notebook outputs and execution counts are cleared in the reviewed copies to prevent stale output from being mistaken for results.

## Findings and treatment

| ID | Severity | File | Finding | Treatment |
|---|---|---|---|---|
| NS-001 | High | `static_pipelay.py` | Geometry uses square-root and inverse-trigonometric domains; tension equations can become singular for invalid geometry. | Existing guardrail layer rejects non-finite inputs and invalid geometry before calling the unchanged solver. |
| NS-002 | High | `static_pipelay.py` | Returned force is `Ttens/1000`, which is kN when internal force is N; legacy variable name says tonne-force. | The adapter exposes the raw value as kN and also provides an explicit, separate kN-to-tonne-force conversion using standard gravity. The raw legacy return value is not silently altered. |
| NS-003 | High | `static_pipelay.py` | Stress/tension equations have no independent equation-level benchmark; sign conventions and pressure/bending combinations are not independently established. | No formula rewrite. Independent hand calculation and code-basis review remain open. |
| NS-004 | Medium | `pipelay_profile_ga_optimization.py` | GA maps NaN tension to a fixed value but does not comprehensively reject infinities or non-finite stress ratios; fixed penalty can allow infeasible candidates to be ranked ambiguously. | An isolated fitness contract now rejects non-finite/negative solver results and applies a finite penalty to infeasible stress ratios. It is not wired into the inherited GA entry point; the original objective remains unchanged and optimizer results remain unqualified. |
| NS-005 | Medium | `pipelay_profile_ga_optimization.py` | DEAP creator classes are registered at module import and can conflict on repeated notebook reloads. | Isolated reviewed GA registers classes idempotently and rejects incompatible existing definitions; inherited source unchanged. |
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


### Malahy nonlinear pipelay 2-D and 3-D — reviewed copies
The 2-D and 3-D finite-element notebooks use a time integrator that originally computed `nsteps = round(t_end/h)` and returned a shortened history after Newton failure without a machine-readable completion flag. This creates two demonstrable software risks: non-integral `t_end/h` can end before or after the requested horizon, and a failed solve can be mistaken for a complete run if a caller only consumes the returned arrays.

Isolated reviewed copies now:
- take a shortened final time step so the integration reaches the exact requested `t_end`;
- validate positive finite step size and a damping ratio strictly between zero and one;
- return `completed`, `failure_time`, and `failure_message` fields, rather than exposing a truncated history without explicit status;
- preflight node coordinate shape/finiteness, pipe section geometry and positive stiffness/mass, support geometry, positive nominal lay tension, waterline/seabed ordering, and positive stress-free element lengths.

These are software robustness controls. The finite-element equations, element force formulation, drag/inertia terms, contact law, and material model have not been re-derived or changed. Neither reviewed notebook has been executed; no 2-D/3-D parity, mesh convergence, time-step convergence, energy balance, or benchmark claim is made.


### Pipelay initiation and abandonment/recovery (A&R) — reviewed copy
Static review of the A&R line model found a continuation-control defect: after a failed Newton step halves the continuation increment, a later successful step multiplies it by 1.5 without clamping the result to `dp_max`. When the previous increment is between `2/3 dp_max` and `dp_max`, this can exceed the configured maximum step. The reviewed copy now caps growth at `dp_max` and rejects non-positive/non-finite continuation limits. It also adds input contracts for node mesh, element connectivity, stress-free lengths, section properties, support geometry, contact parameters, wire length and pipe pay-out scale. Original A&R notebook remains unchanged; the reviewed copy has not been executed. Contact search coverage, line/pipe constitutive equations, support reactions, and stage equilibrium remain to be checked against independent calculations.


### OTEC cold-water pipe dynamics — reviewed copy
The inherited transient routine computes `n = round(T/dt)` and advances by a constant `dt`. For a user-selected final time not divisible by `dt`, the simulated horizon can finish before or after the requested time. The reviewed copy constructs a final shortened interval and recomputes Newmark coefficients for that interval, validates the spatial interval count and positive finite time/pipe/fluid inputs, and rejects non-finite displacement updates. It also retains the prescribed top-node contribution in the initial acceleration balance. Original OTEC notebook remains unchanged and the reviewed copy has not been executed. The spectrum discretization, random-phase convergence, hydrodynamic coefficients, boundary conditions, spatial/time-step convergence and physical stability interpretation remain unverified.


### PDE-based 3-D pipelay dynamics — reviewed copy
The static nonlinear root solve and transient `solve_ivp` call originally had no mandatory post-solve success/finiteness/final-time checks before their state arrays were consumed. The reviewed copy now stops on unsuccessful or non-finite static roots, unsuccessful dynamic integration, incomplete final-time coverage, or non-finite dynamic states.

Two more important model-form issues were found and intentionally left unresolved rather than changing force balance without derivation:
- `f7`, assembled from the seabed-contact law `sigma`, is computed but commented out of both the static and dynamic residual vectors. The present model therefore excludes that contact contribution.
- The static vessel boundary force vector comments out `g_eta`, while the dynamic boundary equation includes the restoring term `g_eta = T.G @ eta`. Static equilibrium and dynamic initial-state force balance are not demonstrably consistent.

The reviewed copy records these warnings explicitly. The original notebook remains unchanged. The seabed-contact and restoring terms require confirmation from the governing derivation and independent equilibrium checks before any decision to enable or disable them. No PDE model output has been executed or validated.


### Robotic S-lay 2-D / with-stinger dynamic solvers — reviewed copies
The inherited notebooks call `solve_ivp` without checking its success flag, final-time coverage, or finiteness before downstream post-processing. Their returned adaptive time grid is non-uniform, but a later acceleration reconstruction divides velocity differences by a single scalar `dt = max_t / number_of_samples`. This is inconsistent with the actual adaptive intervals and also uses the wrong sample-count denominator.

The reviewed copies now check `fsolve` convergence/finiteness, check dynamic integration success/final-time/finiteness, and divide each velocity difference by its matching `np.diff(t_)` interval. The stinger version also checks every intermediate static continuation solve. Original robotic S-lay notebooks remain unchanged; reviewed copies have not been executed. The multibody equations, hydrodynamic loads, generalized-coordinate transformations, stinger contact law, mass-matrix conditioning, and mesh/time-step convergence remain open for independent derivation and benchmark.


### Single-vessel tandem-lift loss-of-load model — reviewed copy
The inherited single-vessel lifting model did not enforce success/finiteness/final-time checks on the coupled and post-release `solve_ivp` phases before consuming dense-output solutions. The reviewed copy adds those checks and validates integration tolerances. The state-space radiation fit also selected a best `least_squares` result without requiring successful finite convergence; the reviewed copy now rejects an all-failed/non-finite fit. Finally, the inherited passivity printout used `min(Bhat)/max(Bhat)`, a ratio that does not prove non-negativity (both extrema can be negative while the ratio is positive). The reviewed copy reports minimum/maximum damping and a separate non-negativity screen over the sampled frequency grid; this is only a screening diagnostic, not a proof of continuous-frequency passivity. Original notebook remains unchanged; reviewed copy has not been executed.


### Two-vessel tandem-lift model — additional numerical controls
The two-vessel reviewed copy now carries the same coupled/released-vessel integration success, finite-state and final-time checks as the single-vessel model. Its radiation least-squares fit must converge to finite residues, and its damping passivity report uses sampled-frequency non-negativity rather than the invalid min/max ratio. These checks supplement the existing strict load-share, rope-angle and load-COG preflight. They do not validate the coupled mass matrix, station-keeping loads, hydrodynamic interaction, radiation-model passivity between sampled frequencies, or the physical load-transfer sequence. The reviewed copy remains unexecuted.


### Static pipelay solver / genetic-optimization entry point — unit and fitness handling
A source-to-source comparison of `ocean_intella/pipelay_profile_optimization/static_pipelay.py` and the separate static-analysis tool in `ocean_intella/quacking_dolphin/logic.py` confirms a force-unit labelling conflict: the former calculates tension in newtons and divides by 1,000, so its returned value is **kN**, despite the local variable name `Ttens_tonnef`. The separate tool applies the additional factor `0.1019716213` and returns tonne-force. The inherited GA imports the kN-returning function but treats the result as tonne-force in its fitness/reporting. For feasible candidates, this constant scaling does not by itself change the ranking of a pure tension-minimization objective, but the reported unit is wrong and downstream thresholds/reporting can be misinterpreted.

The inherited GA also replaces only NaN tension with a fixed value; it does not reject infinite tension or non-finite stress ratios, and NaN stress-ratio comparisons can fall through as if constraints were satisfied. The isolated reviewed GA copy routes inputs/results through the existing preflight adapter, uses explicit tonne-force conversion, rejects non-finite/invalid results, applies a dominant infeasibility penalty, and refuses to report a best candidate if no feasible solution exists. The original solver and GA files remain unchanged. No optimization run was executed; candidate feasibility and engineering equations remain unvalidated.



### Monopod reviewed notebook — stale execution references and sign convention
A follow-up cell-by-cell static inspection found two stale expressions, `solutions[0]` and `solutions[1]`, left behind after the eigenvalue-root variable was renamed. Those cells would raise `NameError` when executed even though every individual code cell passes Python syntax parsing. The reviewed copy now replaces the stale references with explanatory comments.

The same pass removed a hard assertion `xi21_ > 0` and the associated “hence clockwise rotation” statement. A mode-shape component's directional interpretation depends on the adopted generalized-coordinate and sign convention; the notebook did not state that convention sufficiently to justify a universal directional claim. The mode-shape ratios remain available for review without assigning rotation direction. The original notebook remains unchanged. A regression test checks that stale references and the unsupported assertion are absent. The reviewed notebook remains unexecuted.


### Genetic-algorithm elitism helper — missing hall-of-fame precondition
The inherited `eaSimpleWithElitism` helper calculates `halloffame.items` before checking whether `halloffame` is `None`. A caller omitting this required argument therefore receives an incidental `AttributeError` instead of the documented `ValueError`, and the check occurs only after the initial invalid-individual evaluation. It also zips evaluated individuals and fitness results without verifying that the map operation returned one result per individual.

An isolated `reviewed_solvers/elitism_reviewed.py` now validates the required hall-of-fame object, population size, elite capacity, generation count and crossover/mutation probabilities before evaluation; it also verifies evaluation-result cardinality. The reviewed GA copy now uses this helper. The inherited helper remains unchanged. No GA optimization was run; this is an optimizer orchestration/software contract, not evidence of an engineering optimum.


### Reviewed GA — idempotent DEAP class registration
The inherited optimizer calls `creator.create` for `FitnessMin` and `Individual` unconditionally at module import. Repeated module execution/reload can overwrite process-global DEAP creator classes while existing objects may still reference the previous classes. The reviewed GA copy now registers these classes only when absent and rejects incompatible pre-existing definitions rather than silently replacing them. The inherited GA remains unchanged. No optimizer run was executed.


### Static pipelay GA — inherited stress-ratio lower bound is a search filter, not an allowable
The inherited GA rejects candidates when touchdown stress ratio is below 0.3 as well as above 0.6, and rejects barge ratio above 0.9. The source provides no derivation or design-code reference for the 0.3 lower bound. A lower stress ratio is not, by itself, evidence of an unsafe design; the lower bound may be a legacy search-window preference, but it must not be represented as an engineering acceptance limit. The reviewed GA copy preserves the legacy numerical search behavior to avoid silently changing candidate selection, but names these values as explicit constants and labels them as unverified search filters rather than design-code allowables. Project design basis and code acceptance criteria must replace or approve these filters before any optimization result is interpreted as compliant.

### Quacking Dolphin static-pipelay tool — integer-only input schema
The inherited Pydantic `StaticAnInput` declares nearly all geometric/material fields as `int`, although the numerical solver and its own GA use fractional values (e.g. pipe OD 323.9 mm, wall 14.2 mm, coating 0.5 mm). This schema cannot faithfully represent the solver's documented continuous-valued input domain; depending on the installed Pydantic version it will reject fractional values or coerce them. The original tool schema is left unchanged in this audit branch. A reviewed replacement schema should use finite constrained real-valued fields and retain the original units/ranges, with explicit integration review before replacing the production tool.


### Static pipelay — dimensional consistency pass (not equation validation)
The source arithmetic was traced dimensionally without altering the governing expressions:

| Quantity | Legacy calculation | Dimensional interpretation |
|---|---|---|
| Steel/coating cross-section | Area in mm² divided by (10^6) then multiplied by kg/m³ | m² × kg/m³ = kg/m (mass per unit pipe length) |
| Weight per unit length | Mass per metre × 9.81 | N/m |
| Displaced water weight | (pi D_{hyd}^2/4) (mm²) × (ho g/10^6) | N/m after mm²-to-m² conversion |
| Roller tension increment | (R,[m]	imes w,[N/m]) | N; added to existing tension in N |
| Firing-line tension | (L_{FL},[m]	imes W_{air},[N/m]+T_{PT},[N]) | N |
| Returned tension | (T_{tens}/1000) | kN, not tonne-force |
| Axial stress | (F,[N]/A,[mm^2]) | N/mm² = MPa |
| Pressure-derived stress | (ho d g) in Pa, then divided by (10^6) | MPa |
| Curvature stress | (E,[GPa]	imes D,[mm]/R,[m]) | Numerically MPa under the stated mixed-unit convention (the (10^9), (10^{-3}), and (10^6) factors cancel as shown). |

This confirms the dimensional labels for the implemented arithmetic and the kN return value. It does **not** verify whether the tension recurrence, bending/pressure stress combination, roller friction sign, or stress acceptance equations are the correct physical/design formulations.

The separate Quacking Dolphin `logic.py` implementation repeats essentially the same equations and applies a final kN-to-tonne-force factor. It is a useful implementation-parity cross-check, but it is not an independent numerical benchmark because it shares the same algebra and assumptions. An independent hand calculation or recognized reference model is still required.


### Independent static-pipelay hand-check — pipe/coating mass and buoyancy
An isolated hand-check module now calculates pipe/coating cross-sectional areas, mass per unit length, displaced-water mass, and air/submerged weight per unit length without calling the legacy solver or its adapter. For the GA's documented fractional reference section (323.9 mm steel OD, 14.2 mm wall, 0.5 mm FBE, 50 mm concrete; densities 7850/1300/2250/1025 kg/m³; legacy `Pi=3.14`, `g=9.81`), the independent reference values are:

- Steel area: 13,808.9036 mm²; FBE area: 509.3080 mm²; concrete area: 58,859.3 mm².
- Hydrodynamic diameter: 424.9 mm.
- Steel/FBE/concrete mass: 108.39989326 / 0.66210040 / 132.43342500 kg/m.
- Displaced seawater mass: 145.26700555 kg/m.
- Air weight: 2,369.07005705 N/m; submerged weight: 944.00073265 N/m.

These values are covered by automated tests. This is a bounded independent benchmark of the section-weight/buoyancy subproblem only. It does not benchmark touchdown geometry, roller friction/tension recurrence, bending stress, combined stress, or the complete static pipelay result. The solver remains unexecuted as a full engineering calculation in this audit pass.

### Fixed-leg platform — wave-dispersion root convergence

The reviewed fixed-leg notebook evaluated the same wavelength equation twice with `fsolve(..., 100)`, ignored solver convergence metadata, and did not check the dispersion residual. The equation is equivalent to the linear finite-depth dispersion relation `omega² = g k tanh(k d)`. For positive finite period, depth and gravity, its right-hand side is strictly increasing for positive `k`, so there is one positive root.

An isolated `engineering_validation/wave_dispersion.py` now brackets that positive root and solves it with Brent's method, validates physical inputs and checks the residual. The reviewed notebook uses this helper and computes wavelength from `2π/k`. Regression tests cover the finite-depth equation, deep-water limiting behavior, and invalid inputs. This is a numerical root-finding/convergence improvement; the dispersion equation and physical parameters are unchanged. The original fixed-leg notebook remains untouched and neither original nor reviewed notebook has been executed.


## PDE pipe mass parameter — shared gravity and inertia basis

A source-level inspection of the reviewed PDE notebook establishes that the single input mp = 125.90 (commented as "submerged pipe weight" but dimensioned [kg/m]) is used in multiple physically distinct roles:

- The translational pipe inertia block in fun1() is assembled directly from mp as a line-mass coefficient.
- The pipe rotary inertia terms I1, I2, and I3 are also calculated from that same mp and the pipe radii.
- The distributed gravity load is separately formed as fe_g = [0, 0, -mp*9.81].

The notebook also defines water density qw = 1025 kg/m³ and pipe diameters, but the inspected source does not derive mp from steel, coating, contents, or displaced-water contributions. The pipe inertia block contains no separately identified pipe hydrodynamic added-mass matrix; T.MA is the vessel's six-DOF added-mass matrix, not pipe added mass.

This creates a material model-form ambiguity: the same quantity is treated as the pipe's inertial line mass and as the mass basis for a net submerged gravity load. If mp is already a net submerged mass (as its comment suggests), using it as structural translational and rotary inertia may under-represent pipe inertia. If mp is structural mass, mp*g alone does not document displaced-water buoyancy. Hydrodynamic added mass is a further distinct term and must not be conflated with static buoyancy.

The prior geometric hand-check (bare steel annulus minus external displaced seawater) numerically approaches 125.90 kg/m for the stated dimensions and densities, but that consistency does not establish the intended physical meaning or upstream provenance of the notebook constant.

**Disposition:** unresolved engineering blocker. Obtain the original mass-property schedule and hydrodynamic model definition; explicitly partition structural mass (steel/coating/content), displaced-water buoyancy, and pipe added mass; then derive translational and rotary inertia and gravity terms independently. Do not substitute one partition into the solver by assumption. No notebook equation or numerical output was changed, and the notebook remains unexecuted.


### PDE pipe hydrodynamic drag — local/global frame consistency blocker

A source-level trace of the reviewed notebook identifies a coordinate-frame inconsistency in the anisotropic quadratic drag path:

- The pipe centerline position and its rates are stored as global components `(x,y,z)` and `(dx,dy,dz)`. The element constitutive expression in `ne()` compares the global centerline derivative with `R @ [1,0,0]`, establishing `R = Ret_e_t(...)` as the local-to-global pipe orientation map.
- `f_t_d(dx,dy,dz)` subtracts the three current components and applies distinct axial/transverse quadratic terms directly to those three components. It does not receive `R` and does not first transform the relative velocity into the pipe-local frame.
- The element load assembly then premultiplies that result by `R` in `Ret_e_t(...) @ f_t_d(...)`, treating the result as a local-frame force before mapping it to global coordinates.

For a generally oriented pipe, the anisotropic drag law must use the relative velocity in the pipe-local frame, then map the resulting local force back to global coordinates. Applying the axial/transverse split to global x/y/z components and subsequently rotating the force is not frame-objective; the force can depend on the arbitrary global coordinate orientation. The issue may be hidden when the pipe axis happens to align with global x.

Added isolated helper `engineering_validation/pde_hydrodynamic_drag_audit.py` and regression tests for the aligned limit, common-rotation covariance, invalid rotations/domains, and numeric overflow. The helper illustrates the required frame transformation but is deliberately not wired into the notebook: the intended hydrodynamic coefficient convention, current-vector frame, force sign, and governing Morison formulation must first be confirmed. No inherited drag coefficient, force term, solver equation, notebook output, or engineering result was changed. The reviewed notebook remains unexecuted.

**Disposition:** open model-form blocker. Confirm the source's local/global frames and current convention, derive the drag vector in the pipe-local frame, independently benchmark an inclined straight-pipe case, then integrate only after review. This finding is separate from the unresolved pipe added-mass and structural-mass/buoyancy partition.


### PDE dynamic seabed-contact force is computed but omitted from the acceleration residual

A second, distinct contact-path issue is visible in dynamic_func():

- At the lower node (j == 0), the code evaluates fun7_2(...) and stores the result in f7.
- At other nodes, f7 is set to a zero vector.
- The assembled acceleration right-hand side is f_sum = -(f2 + f3 + f4 - f5 + f6 + f8). The intended + f7 contribution is explicitly commented out.

Thus the lower-node contact candidate is calculated and stored but has no effect on X_raw = solve(f1, f_sum). In addition, contact is evaluated only at the lower endpoint; there is no distributed seabed-contact contribution along a finite laid-pipe domain. The lower endpoint is separately clamped, so a boundary reaction and distributed pipe/seabed contact must not be conflated.

Added a source-level regression test that pins the distinction between contact evaluation/storage and exclusion from the dynamic residual. This test does not assert that simply uncommenting f7 would be physically correct. Before any integration, define whether the model is a suspended span with a prescribed touchdown boundary or includes a finite laid section; derive the appropriate boundary reaction and/or distributed contact weak form and verify signs, nodal assembly, and energy behavior. No contact force was activated, and no notebook was executed.

**Disposition:** open dynamic seabed-contact model-form blocker. The prior scalar penalty-law continuity tests do not close this assembly gap.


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


## PDE anisotropic pipe drag — corrected local-frame reference diagnostic (2026-12-15)

- Re-inspection of the isolated drag reference helper found that its first version applied componentwise `abs(v_i) v_i` to all three local components. That did **not** reproduce the inherited transverse law, which uses the combined transverse speed `sqrt(v_2^2+v_3^2)` multiplying both transverse components. The helper has now been corrected and a dedicated 3-4-5 transverse-velocity regression case added.
- The corrected reference computes relative global velocity, transforms it with `R.T` into the pipe-local frame, applies axial `|u|u` and transverse `sqrt(v²+w²)[v,w]` drag terms, then maps the force back with `R`.
- Source trace: the notebook's centreline coordinates/rates are global, `Ret_e_t` is used as local-to-global in the constitutive kinematics, but `f_t_d(dx,dy,dz)` applies axial-vs-transverse decomposition directly to global x/y/z before `Ret_e_t @ f_t_d` maps the result again. This makes the drag direction depend on the global coordinate axes rather than the pipe axis for a generally oriented pipe.
- Source basis: Jensen et al., *A nonlinear PDE formulation for offshore vessel pipeline installation*, Ocean Engineering 37 (2010), 365–377, DOI `10.1016/j.oceaneng.2009.12.009`, Eqs. (34)–(36), defines the relative velocity as `v_tr = R_et.T @ (u_dot - v_current_e)`: spatial current subtraction followed by pipe-local decomposition. The paper's drag vector is then mapped to the spatial frame.
- The reviewed notebook copy has now been corrected to call the isolated helper from its drag function and to remove the second, duplicate `Ret_e_t` rotation in both element load assemblers. The helper retains the inherited `DT` coefficients, diameter, water density, combined transverse-speed law, and force sign path. This is a source-backed frame correction, not coefficient calibration or complete Morison validation.
- The correction assumes `dv1_curr`, `dv2_curr`, and `dv3_curr` are spatial-frame current components, consistent with the paper's definition and the notebook's global centreline kinematics. Their upstream data provenance must be confirmed before production use. Although the current input values for water current are zero, pipe velocity can still be nonzero and the corrected local-frame decomposition can change drag direction/magnitude for an inclined pipe; no claim of unchanged dynamic drag is made.
- Regression coverage checks the local drag law, 3-4-5 transverse case, common global-rotation covariance, invalid inputs/overflow, and that the reviewed notebook uses the helper without a second rotation. The original notebook remains untouched; the reviewed notebook remains unexecuted.


### PDE seabed contact weak-form assembly — source comparison — 2026-12-15

- Re-read Jensen et al. (2010), DOI `10.1016/j.oceaneng.2009.12.009`, Eqs. (38) and (96)–(97). Equation (38) defines the nonlinear seabed spring on pipe sections in contact. The Galerkin weak form (Eq. 97) includes the distributed integral `∫₀ᴸ <f_g + r_e, u> dS`; the contact contribution is not merely a lower-boundary nodal reaction.
- In the reviewed notebook, `fun7_1` and `fun7_2` define element shape-function contributions, but only `fun7_2` is evaluated in the `j == 0` branch. All interior-node `f7` entries are zero. More importantly, the static residual explicitly comments out `+ f7`, and the dynamic acceleration residual also comments out `+ f7`. Therefore the seabed spring contributes to neither assembled residual, even at node 0.
- This is a confirmed difference from the cited weak form, not proof that the chosen operating case has a nonzero contact zone. The physical impact depends on the intended modeled domain, reference geometry, and whether any finite pipe interval penetrates/contacts the seabed. A clamped endpoint alone does not reproduce the distributed contact integral when a finite contact interval is in scope.
- Added source-level regression guards to preserve this finding and prevent the audit from accidentally treating the helper's existence as assembled contact. No contact term was activated: the contact domain, interpolation, sign convention, and equilibrium/reference treatment must be established before a correction is made. The reviewed notebook remains unexecuted.


### PDE inherited rotary inertia — layer-resolved diagnostic — 2026-12-15

- The reviewed notebook defines `I1 = 0.5*mp*(ro²+ri²)` and `I2 = 0.25*mp*(ro²+ri²)`. These are the polar and diametral mass moments for a homogeneous annular line-mass distribution. The formulas themselves are geometrically consistent for that assumed distribution; they do not establish that the inherited scalar `mp` is the correct mass basis.
- Extended the independent mass-property diagnostic to compare these inherited expressions with layer-resolved polar/diametral moments for the supplied concentric steel, coating, contents, and marine-growth schedule. This exposes the sensitivity to both the scalar mass and radial distribution of the material layers.
- Added tests for the bare-pipe inherited-mass mismatch, a multilayer schedule, and invalid mass/geometry inputs. Results remain `REVIEW_REQUIRED`; no solver inertia, gravity load, or added-mass term was changed.
- The diagnostic assumes concentric uniform layers and empty or completely full contents. Partial filling, eccentric contents, nonuniform coating, end fittings, and certified schedule provenance remain outside scope.

### PDE pipe translational mass versus submerged restoring load — source-backed mismatch — 2026-12-15

- Rechecked the governing reference, Jensen et al. (2010), A nonlinear PDE formulation for offshore vessel pipeline installation, DOI 10.1016/j.oceaneng.2009.12.009, official author PDF: https://www.fossen.biz/publications/2010%20Jensen%20et%20al%20JOE.pdf. Equation (28) uses physical pipe mass per unit length m_P for translational inertia; Eq. (30) defines the section inertia tensor; Eq. (33) applies gravity and buoyancy separately as (m_P - rho_w A) g e_3. The paper's hydrodynamic section (Sec. 2.5.2, Eqs. 34–36) explicitly says the added-mass term is small for low-velocity pipelay applications and may be neglected, retaining drag. Thus absence of pipe added mass is a documented reference-model simplification, not automatically a defect; applicability to the intended use must be decided separately.
- In the reviewed notebook, mp=125.90 kg/m is commented as “submerged pipe weight” and is reused both in the translational inertia matrix (A=mp*...) and gravity load (fe_g=-mp*g). For the notebook geometry OD 0.762 m / ID 0.696 m, an independent bare-steel check using 7850 kg/m3 and the declared seawater density 1025 kg/m3 gives steel mass 593.2818 kg/m, displaced-water mass 467.4376 kg/m, and net submerged mass 125.8441 kg/m. The inherited 125.90 is within 0.0445% of the net submerged value but is only 21.2% of the steel structural mass (structural mass is about 4.71 times larger).
- This strongly indicates that the inherited scalar is a net-submerged-mass proxy, suitable in magnitude for the source restoring term, but it is also used as translational inertia where the reference equation requires physical mass. That is a source-backed model-form inconsistency under the stated bare-steel assumptions. Actual pipe schedule, coating, contents, marine growth, and the intended definition of mp still require owner confirmation; do not replace mp speculatively.
- Added source guards and quantitative regression checks. No solver equation, parameter, or notebook output was changed. The notebook remains unexecuted. This finding is a material readiness blocker.
