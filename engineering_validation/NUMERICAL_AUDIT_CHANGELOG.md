# Numerical Audit — Change Addendum

**Date:** 2026-12-14  
**Branch:** `audit/engineering-hardening`

## Additional static pipelay domain defect closed

The legacy solver computes the lay-off horizontal tension as:

`H = TLO - Wsub * (d - hLO)`

and subsequently divides by submerged weight to obtain `RTD = H/Wsub`, then uses `Es/RTD` in the bending-stress calculation. The earlier pre-flight guardrails verified positive submerged weight and a non-singular trigonometric denominator, but did not explicitly reject non-positive `H`. That left a zero/negative lay-off radius path insufficiently guarded.

The guardrail now:
- requires positive water depth;
- calculates the same lay-off height and tension terms used by the legacy solver;
- rejects non-finite or non-positive horizontal tension before the legacy solver is called.

Regression tests cover zero water depth and a positive but too-shallow depth that produces non-positive lay-off horizontal tension. The original solver equations are unchanged.

## Reviewed notebook copies

Two isolated copies are maintained:
- `reviewed_notebooks/fixed_leg_platform_reviewed.ipynb`
- `reviewed_notebooks/three_legged_jackup_rig_reviewed.ipynb`

The original inherited notebooks remain unchanged. Reviewed copies have cleared execution outputs and are explicitly marked not executed. Static tests assert the targeted source corrections and clean notebook execution state.

## CI correction history

The first reviewed-notebook CI run caught a missed text replacement in the fixed-leg point-load time argument. The reviewed copy was corrected to use `t_`, and the test now checks that exact source expression. The follow-up workflow is the acceptance evidence; earlier failed workflow attempts are retained in GitHub Actions history and are not treated as passing evidence.

## Remaining gates

No notebook execution, independent numerical benchmark, convergence study, hydrodynamic model validation, class review, or design acceptance is claimed. Those remain open in `DEEP_NUMERICAL_STRUCTURAL_AUDIT.md`.

## Jack-up spectrum unit-basis clarification

The reviewed jack-up copy now makes the empirical parameterization explicit as `Hs_m = 15` and `B = 3.11/Hs_m**2`. The coefficient 3.11 is retained with its metre-based significant-height convention; converting Hs to feet while retaining 3.11 would be an incorrect change. The response spectrum's dimensional output remains in the notebook's imperial system through `g` in ft/s². The separate Morison inertia-density correction (`rho_g/g`) remains applied.

This clarification was made after checking the significant-height parameterization; no numerical outputs are asserted because the reviewed notebook has not been executed.


## Monopod reviewed-copy execution-path cleanup

A cell-level review found stale `solutions[0]` / `solutions[1]` references after the eigenvalue-root refactor. They would raise `NameError` at execution despite passing AST syntax checks. The reviewed copy replaces these with comments and adds regression coverage.

A subsequent cell contained the hard assertion `xi21_ > 0` and inferred clockwise rotation. Because directional interpretation requires an explicit generalized-coordinate/sign convention, that assertion and inference were removed; mode-shape ratios remain available without a direction claim. The original notebook is unchanged and the reviewed copy remains unexecuted.


## Reviewed GA orchestration helper

Static inspection found that the inherited elitism helper dereferenced `halloffame.items` before checking for a missing hall-of-fame argument, and silently accepted a fitness-map result count mismatch through `zip`. The isolated reviewed helper now validates its required inputs and checks evaluation cardinality before proceeding. The reviewed GA uses this helper; the inherited `elitism.py` remains unchanged. The GA was not executed.


The reviewed GA also makes DEAP `creator` registration idempotent and rejects incompatible existing creator classes. This avoids silently overwriting process-global class definitions on repeated module execution. The original optimizer remains unchanged.


## Fractional pipelay tool schema and GA search-filter labelling

The inherited Quacking Dolphin Pydantic schema declares most geometry/material fields as integers despite the solver and GA using fractional inputs (e.g. 323.9 mm OD, 14.2 mm wall, 0.5 mm FBE). An isolated Pydantic v2 schema now preserves real-valued inputs, rejects non-finite/unknown fields, and delegates cross-field geometry checks to the existing preflight. It is not wired into the production tool; the original schema remains unchanged pending integration review.

The reviewed GA also names the inherited 0.3–0.6 touchdown and 0.9 barge ratio filters explicitly as legacy search bounds, not verified design-code allowables. The numerical search filter is preserved; no engineering acceptance claim is made.

## Fixed-leg wave-dispersion root-finding improvement

The reviewed fixed-leg notebook's repeated `fsolve` calls for wavelength used a fixed initial guess and discarded convergence information. The reviewed copy now calls an isolated bracketed Brent solver for the mathematically equivalent finite-depth dispersion equation `ω² = g k tanh(k d)`. Input and residual checks plus finite-depth/deep-water regression tests were added. The inherited physical relation and parameter values are preserved; original notebook untouched and no notebook was executed.

## Davit lift nonlinear-solver output guards

Static inspection of the reviewed davit notebook found that `fsolve` convergence status and `solve_bvp` status were checked, but the returned parameters, residual vectors, BVP mesh/state/parameters and interval residual estimates were not explicitly checked for finiteness. The reviewed copy now rejects non-finite outputs after both `fsolve` formulations and after each BVP solve. The checks do not impose a new engineering tolerance, change initial guesses, modify equations, or alter finite converged solutions. Regression coverage verifies that the guard clauses remain present and that the reviewed notebook remains unexecuted with cleared outputs.


## Jack-up spectral-transfer dimensional audit and fixed-leg response sampling review — 2026-12-15

A source-level dimensional audit of the reviewed three-leg jack-up notebook found that its PM elevation spectrum has units ft²·s, while the declared `G_omega2` multiplier and structural transfer denominator make the integrated variance have units s⁴ (so its square root has units s², not ft). The wave-elevation-to-Morison-force transfer and distributed leg-load integration therefore require a documented derivation before `sigma`, deck displacement, shear, or overturning moment can be interpreted as engineering quantities. No missing factor was guessed or inserted; the notebook and equations remain unchanged.

The reviewed fixed-leg notebook also samples 0–29.8 s for a nominal 30 s horizon and tracks the largest signed response before applying absolute value. This is only the absolute value of the positive signed maximum, not necessarily the maximum absolute response. The intended peak definition and endpoint inclusion must be confirmed before changing post-processing. No notebook was executed or modified.


## Jack-up wave-to-Morison transfer derivation and fixed-leg modal audit — 2026-12-15

The jack-up review now derives the full-depth linear-wave Morison inertia transfer per unit surface elevation:
`H_F_eta = N rho C_M (pi D²/4) omega²/k`, reducing to `N rho C_M (pi D²/4) g` in deep water. This establishes that the inherited `G_omega2` is not a force/elevation transfer: it uses mass density but omits the acceleration factor, and its half-amplitude factor is not justified when the input is already an elevation spectrum. The PM angular-frequency form is retained; the factor 2 in the variance integral is separately flagged because the cited one-sided spectral construction uses `A_k²/2=S Delta omega`. No jack-up equation was wired or recalculated. Isolated Morison/SDOF transfer references and unit tests were added.

The fixed-leg eigenvector normalization is mathematically appropriate for symmetric M/K when modal orthogonality is satisfied. Two concrete response-path defects were found and corrected in the reviewed copy only: (1) the physical load components were generated using different structural natural frequencies instead of the declared common wave frequency; (2) physical DOFs were reconstructed using mode-vector dot products rather than `q=Phi eta`. The reviewed notebook now uses the declared wave frequency for all physical load components and reconstructs the response with the mode matrix. Its outputs remain cleared and it was not executed. Independent modal normalization, force projection, reconstruction helpers, and source regression tests were added.

Remaining gates include jack-up spectrum band convergence and equal-leg load-sharing assumptions; fixed-leg damping/classical-mode validity, physical force-vector basis, member phase effects, drag scope, and peak/time-grid semantics. These changes are source review and isolated helper tests only, not engineering validation.


## Independent jack-up spectral benchmark and fixed-leg modal damping — 2026-12-15

Added a standalone jack-up reference benchmark that does not import or call the inherited solver/notebook. It carries the Airy-wave full-depth integral into the Morison inertia force/elevation transfer, applies the complex SDOF dynamic-stiffness transfer, forms the response spectrum, and numerically integrates its variance. The inherited spectral integral is reproduced separately for diagnostic comparison, not accepted as a valid displacement result.

The benchmark currently uses an explicitly labelled deep-water wave-number relation because the inherited jack-up notebook does not provide water depth. Project comparison remains blocked until water depth and finite-depth dispersion are supplied. Equal-leg coherence, omitted drag/shielding, spectral convention and band convergence remain explicit review gates. The benchmark is reference-only and has not been connected to the notebook.

For fixed-leg modal damping, added an isolated classical-damping construction for a complete mass-normalized modal basis:
`C = M Phi diag(2*zeta_i*omega_i) Phi.T M`.
Tests check that projection returns the declared diagonal modal damping and rejects non-orthogonal modes. This diagnoses the mathematical consequence of the notebook's assumed modal damping ratios; it does not validate the assumed 5% damping or establish that the real platform has classical damping.

The fixed-leg member-level load path remains open: the two generalized load components need to be traced back to member-wise Morison forces, coordinate transformations, nodal assembly, and independent resultant force/moment checks. Original notebooks and production equations remain unchanged.
