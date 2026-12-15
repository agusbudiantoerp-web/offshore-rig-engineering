# Second-Pass Equation-Level Review Notes

**Date:** 2026-12-14  
**Branch:** `audit/engineering-hardening`  
**Disposition:** additional static equation review; no engineering equation has been changed in this pass.

## 1. Static pipelay — equation path and limits of current evidence

The inherited `static_pipe_lay` path was traced from section geometry through line weights, geometric construction, lay-off tension, roller recurrence, and reported stress ratios.

### 1.1 Quantities and unit path that are internally traceable

- Steel, FBE and concrete annular areas are calculated in mm².
- Multiplication by density [kg/m³] and division by 10⁶ gives mass per unit length [kg/m].
- Multiplication by 9.81 gives line weight [N/m].
- Displaced external circular area [m²] times seawater density [kg/m³] gives displaced mass per unit length [kg/m]; multiplying by gravity gives buoyancy line load [N/m].
- `R[m] * W[N/m]` in the roller recurrence has units N, consistent with tension terms.
- `LFL[m] * Wair[N/m] + TPT[N]` has units N.
- `Fa[N] / As[mm²]` is numerically MPa because 1 N/mm² = 1 MPa.
- The pressure-derived terms are calculated in Pa and divided by 10⁶ before combination with MPa terms.
- The bending expression `Es[GPa] * D[mm] / R[m]` is numerically MPa under the mixed-unit convention used by this source.

This is a unit trace, not proof that the underlying force balance, sign convention, or stress acceptance criterion is physically correct.

### 1.2 Roller recurrence and load-path questions left open

The source recurrence is preserved exactly:

`T2 = [T1 + R w { μ(sin φ1 - sin φ2) - cos φ1 + cos φ2 }] / [1 - μ sin((φ1-φ2)/2)]`

The algebraic unit balance is consistent (numerator N, denominator dimensionless). However, a trustworthy independent verification still needs:
- the source derivation and definition of positive `φ`, positive pipe travel, and positive roller reaction;
- whether `w` is the correct local air/submerged line weight for each roller arc;
- confirmation that the friction contribution has the correct sign for the actual direction of sliding;
- derivation of the denominator from the stated contact/friction assumptions;
- a limiting-case comparison against a separately derived free-body balance for zero friction and for a roller arc with zero distributed weight.

No independent source derivation or benchmark case is currently present in the repository. The recurrence is therefore **not modified**. A test that merely re-implements this same expression would be a parity test, not independent verification.

### 1.3 Touchdown, lay-off and stress combination

The code computes `H = TLO - Wsub*(d-hLO)`, `RTD=H/Wsub`, axial stress, bending stress, pressure-related longitudinal stress and hoop stress, then combines longitudinal/hoop values using `sqrt(σL² + σH² - σLσH)`.

Open verification items:
- independently derive the touchdown catenary/lay-off geometry and the relationship between `H`, `Wsub`, and `RTD`;
- confirm whether `RTD` is the physical local radius intended by the bending stress formula;
- establish the pressure sign convention and whether the pressure terms represent differential external pressure or another loading state;
- verify that the selected longitudinal/bending combinations and hoop interaction are the intended governing stress criterion for the design basis;
- establish allowable stress ratios from the applicable project code/design basis rather than treating the inherited 0.6/0.9 GA filters as code allowables.

The current independent hand-check covers section areas, mass, buoyancy and line weights only. It does not cover roller recurrence, touchdown geometry, tension, bending, or combined stress. No full-solver benchmark is claimed.

## 2. Monopod — frequency-dependent generalized eigenproblem

The reviewed notebook defines:
- `k1(ω) = 2.16e9 (1 - 0.0318 ω)`;
- `k_theta(ω) = 3.63e12 (1 - 0.137 ω)`.

It then assembles `K` using both functions evaluated at `1.24`, and solves `det(K - λ M)=0`. The resulting algebraic eigenpairs belong to that **frozen-coefficient matrix**. They do not by themselves solve a frequency-dependent problem in which the soil impedance is evaluated at each candidate modal frequency.

Before reformulating, the audit needs the cited source's definitions and derivation for:
- the two generalized coordinates and their units/sign convention;
- the mass and inertia matrix and any coordinate scaling;
- the soil stiffness/impedance approximation, its valid frequency range and whether it represents stiffness only or a complex dynamic impedance;
- the intended coupling and gravity/buoyancy restoring terms;
- the correct characteristic equation when the stiffness depends on the unknown frequency.

The reviewed copy's symbolic residual is only an algebraic check for the frozen matrix. It is not evidence of physical validity, self-consistency, damping, or stability. No root solver or matrix formulation has been changed in this pass.

## 3. PDE pipelay — residual completeness and equilibrium consistency

The reviewed copy confirms that `f7` is calculated at the seabed boundary node but excluded from the assembled static and dynamic residual sums. It also confirms that the static vessel boundary vector comments out `g_eta`, while the dynamic vessel equation includes `T.G @ eta`.

These are demonstrable implementation facts. Whether they are defects or intentional model choices cannot be determined from the code alone. Required evidence:
- the weak-form / strong-form boundary equations identifying seabed contact and its sign;
- contact activation, admissible penetration and complementarity/penalty convention;
- the exact definition of the static and dynamic vessel reference states;
- an equilibrium residual check at the static solution and an initial-acceleration check using that same state;
- a controlled comparison with and without each term only after the governing equations and sign convention are documented.

No force-balance term has been toggled.

## 4. Change-control conclusion

- Original solver source and inherited notebooks remain unchanged.
- Reviewed copies remain isolated under `engineering_validation/reviewed_notebooks/`.
- No notebook, GA optimization or application was executed.
- No numerical result, offshore design, class compliance, or operational fitness is validated by these static reviews.
- These models remain research/preliminary only until independent equation derivation, benchmark, convergence and qualified engineering review are completed.

## 5. Fixed-leg wave input consistency — rounding diagnostic

The reviewed fixed-leg notebook derives wave number from the linear dispersion relation using period 15.4 s, depth 61 m and gravity 9.81 m/s². This gives approximately 0.02014643658 rad/m and angular frequency 2π/T ≈ 0.40799904592 rad/s. The inherited notebook also carries rounded values k = 0.0201 rad/m and omega = 0.408 rad/s.

The difference is consistent with the displayed input precision (the wave-number relative difference is about 0.23%). It is not evidence of a physical-model defect. The reviewed copy now calls `check_linear_wave_input_consistency` and reports whether the supplied values fall within a configurable 0.5% rounding tolerance. It does **not** replace the supplied `k` or `omega`, so the historical model inputs and downstream hydrodynamic expressions are not silently changed. Larger discrepancies fail closed with a review-required error.

Regression tests cover the rounded case, a material mismatch, and invalid/non-finite inputs. This is an input-consistency diagnostic, not validation of the wave theory, hydrodynamic loading, or structural response.

## 6. Static pipelay roller recurrence — independently integrated zero-friction limit

A bounded independent check has now been added for the `mu=0` limit only. For a circular arc of radius (R), constant vertical line load (w), and the source's stated angle ordering, the frictionless tangential equilibrium is integrated as (dT/d\phi=-Rw\sin\phi). The benchmark evaluates that integral by independently implemented Gauss–Legendre quadrature, rather than copying the source recurrence.

The regression test extracts the nested legacy `T2` function from the unchanged solver and compares its zero-friction output against the quadrature benchmark over multiple angle intervals, including a reversed interval. This confirms the source recurrence's zero-friction limit under the stated sign convention and test cases.

**Scope limitation:** this does not validate the finite-friction term, the denominator (1-\mu\sin((\phi_1-\phi_2)/2)), roller normal reaction, sliding direction/sign convention for nonzero friction, local selection of air/submerged line weight, or the full pipelay solver. Those remain open; no source engineering equation was changed.


## 7. Static pipelay finite-friction denominator — numerical preflight only

The existing input preflight evaluates the actual three roller-arc angle pairs generated from the supplied stinger/over-bend geometry and checks the inherited denominator `1 - mu_roller * sin((phi1 - phi2)/2)` for non-positive or near-zero values. A regression case now exercises a finite-friction input that drives at least one denominator outside the admissible numerical range, and verifies rejection before the legacy solver is called.

This is a defensible numerical guard against division by zero, sign reversal, and extreme amplification in the implemented expression. It does **not** prove that the denominator itself is the correct contact-mechanics law, establish the friction sign convention, or validate any non-zero-friction tension result. No friction equation, friction coefficient, or engineering output was changed. The finite-friction model remains open pending an independent free-body derivation and benchmark with documented sliding direction and roller normal reaction.


## 8. Monopod soil-fit positive-frequency domain — bounded mathematical check

The reviewed notebook defines the empirical linear factors `1 - 0.0318*omega` for sliding stiffness and `1 - 0.137*omega` for rocking stiffness, with omega in rad/s. These factors cease to be positive at 1/0.0318 ≈ 31.45 rad/s and 1/0.137 ≈ 7.30 rad/s respectively. Therefore the common positive-stiffness domain of the two supplied fits is strictly `0 <= omega < 7.29927 rad/s`; the rocking fit controls the upper bound. The notebook's displayed frequencies 1.24 and 2.73 rad/s lie inside this mathematical domain.

Added `engineering_validation/monopod_soil_stiffness_domain.py` and regression tests to make this narrow extrapolation boundary explicit and reject negative/non-finite frequencies or non-positive fit factors. This is a guard on the algebraic domain of the inherited empirical expressions only. It does not establish calibration validity, physical passivity, correct soil impedance, or a self-consistent frequency-dependent eigenpair. The reviewed monopod matrix still evaluates the stiffness functions at fixed 1.24 rad/s before solving its eigenproblem; that model-form issue remains open and no eigen-solver or engineering output was changed.

## 9. Monopod 2-DOF stiffness-matrix symmetry diagnostic

The reviewed notebook defines the generalized mass matrix as diagonal and assembles the off-diagonal stiffness terms from separate expressions:
- `K12 = -m*hG/JG * (k_theta(1.24) - m0*g*hG + mb*g*hb)`
- `K21 = -hG*k1(1.24)`

Using the notebook's displayed parameter values gives approximately:
- `K12 = -6.4079198156e10`
- `K21 = -6.3697185216e10`
- relative off-diagonal mismatch `|K12-K21| / max(|K12|, |K21|) ≈ 0.00596` (about 0.60%).

The entries have compatible generalized-force units for the stated translational/rotational coordinates. For a conservative system derived from a scalar potential in consistently defined generalized coordinates, a symmetric tangent stiffness is normally expected. However, the notebook does not document the full coordinate transformation, derivation, or whether the reduced soil model introduces a non-conservative/non-reciprocal coupling. The 0.60% difference may reflect rounded empirical inputs, a transcription error, or a model feature; code evidence alone cannot decide which.

Added `engineering_validation/monopod_matrix_diagnostic.py` and regression tests to report this mismatch and reject non-finite matrix entries. The helper deliberately imposes **no pass/fail symmetry tolerance** and does not modify `K`, coefficients, roots, or reported frequencies. Resolve the discrepancy against the cited source derivation before treating the matrix as a physically valid conservative eigenproblem.


## 10. PDE pipelay — exact location and effect of omitted contact/restoring terms

A closer source trace narrows the earlier finding:

- In both `static_solution` and `dynamic_func`, the seabed penalty vector is evaluated only for `j == 0` by calling `fun7_2(...)`. For `j == N-1` and every interior node, `f7` is appended as a zero vector.
- `sigma(x,y,z)` computes a one-sided vertical penalty reaction from the penetration-like quantity `k = -z + d0/2`. Its sign and activation convention still require confirmation against the seabed coordinate definition and governing contact formulation.
- Even the lower-boundary `f7` vector is excluded from the static residual and dynamic acceleration residual by commented assembly terms. Consequently, no seabed-contact reaction enters either currently assembled residual. This is stronger than merely saying that contact is missing at interior nodes: the only nonzero candidate contact contribution is also omitted.
- At the vessel node, static code calculates `g_eta = T.G @ eta`, but the static `F_body` expression comments it out. Dynamic code includes `g_eta` in `F_body`. The static and dynamic boundary models therefore differ in restoring-force inclusion.

The reviewed notebook warning now records this exact load path, and source-level regression tests lock the finding so a future edit cannot silently obscure it. These tests are **not** a decision to activate contact or restoring. Whether the omitted terms are deliberate simplifications, prescribed boundary conditions, or defects must be settled from the cited Jensen/Fossen formulations, the coordinate/reference-state definitions, and the contact sign convention. No force term or engineering output was changed.


## 11. Monopod — quantify frozen-frequency soil-fit sensitivity

The inherited sliding and rocking fit factors were compared at the two frequencies explicitly displayed in the notebook (1.24 and 2.73 rad/s), without rebuilding the stiffness matrix:

| Fit | Factor at 1.24 rad/s | Factor at 2.73 rad/s | Relative change |
|---|---:|---:|---:|
| Sliding, `1-0.0318*omega` | 0.960568 | 0.913186 | -4.9327% |
| Rocking, `1-0.137*omega` | 0.830120 | 0.625990 | -24.5904% |

This demonstrates that the inherited coefficients are not frequency-invariant over the displayed pair, especially the rocking fit. It does not prove the fixed 1.24 rad/s evaluation is wrong: that depends on the source's intended approximation and the meaning of the displayed frequencies. It does establish that a frozen-coefficient eigenpair must not be described as a self-consistent frequency-dependent eigenpair without further derivation.

Added `engineering_validation/monopod_frequency_sensitivity.py`, regression tests, and a diagnostic cell in the reviewed notebook. The diagnostic does not alter `K`, roots, mode shapes, or engineering results. The notebook remains unexecuted.


## 12. PDE pipelay — seabed penalty piecewise-law regularity

The scalar penalty magnitude in the inherited `sigma()` law was transcribed into an isolated review helper without changing the notebook force vector or residual assembly. At the branch transition `k=d0/20`, both branches evaluate to `0.25 * |fe_g|`; their first derivatives both evaluate to `10 * |fe_g| / d0`. The law is therefore value-continuous and first-derivative-continuous at the stated transition, and it is zero at/above the clearance side (`k <= 0`) and non-decreasing for non-negative penetration.

Added `engineering_validation/pde_seabed_penalty.py` and regression tests for the transition value, one-sided numerical slopes, monotonicity, non-negativity, and finite/positive input domain. This confirms only the algebraic shape and numerical input contract of the scalar inherited law. It does **not** establish whether `k=-z+d0/2` is the correct penetration convention, whether the returned negative-`e3` direction is physically correct, what penalty stiffness is appropriate, or whether `f7` belongs in the assembled weak-form residual. The contact vector remains excluded from both reviewed residuals pending derivation; no engineering result is changed.


## 13. Monopod — independent 2-DOF characteristic-polynomial cross-check

The inherited notebook defines diagonal generalized mass terms `m=6.15e8 kg` and `JG=8.8e11 kg m²`, and assembles `K` at `omega=1.24 rad/s`. Reading the stated units, the matrix entries have the expected generalized-coordinate dimensions for translation/rotation ordering: `K11 [N/m]`, `K12 [N]`, `K21 [N]`, `K22 [N m]`. Both off-diagonal terms therefore have the same force dimension, but their inherited values differ: `K12=-6.4079198156e10 N`, `K21=-6.3697185216e10 N`, relative mismatch about `0.5962%`.

An independent scalar quadratic helper now evaluates `det(K-lambda M)=0` without SymPy. For the inherited rounded parameter set it returns `lambda≈1.53758996 s⁻²` and `7.45669121 s⁻²`, corresponding to `sqrt(lambda)≈1.2400` and `2.7307 rad/s`. This cross-checks the arithmetic of the 2×2 generalized eigenproblem and reproduces the notebook's displayed frequencies. It does not establish that the physical matrix is correct, that the soil impedance is appropriate, or that the eigenvalues imply stability.

If the coordinates are a conventional work-conjugate translation/rotation pair and the assembled stiffness derives from a conservative potential using the same generalized coordinates, reciprocal cross terms would ordinarily be expected. The observed mismatch is therefore a material derivation question, not an automatic correction: the source's coordinate scaling, virtual inertia/mass definitions, soil-fit derivation, and any non-conservative/reduced-order terms must be recovered before enforcing symmetry. No matrix entry, root, or mode shape was changed.


### PDE staged-reference / initial-acceleration clarification

A second source-level pass confirms that the catenary reference and dynamic reference are intentionally different stages: `q0` is assembled from the converged static `root_.x` with zero velocities, and dynamic vessel `eta` is measured from that same `root_.x`. At the initial dynamic state, `eta=0`; for zero velocities and `t=0`, velocity-dependent terms and environmental forcing vanish. Since the inherited seabed term is excluded in both static and dynamic residuals, the dynamic acceleration right-hand side reduces to the negative of the static residual (same equilibrium state and force transformations assumed). This is a useful algebraic consistency identity, not a numerical proof: the residual acceptance tolerance, contact omission, and later-time model remain open. The apparent difference in `eta` references is not itself a defect.


The monopod eigen audit was extended to reconstruct the inherited `M` and `K` directly from the notebook's primitive parameters (soil-fit bases and frequency coefficients, masses, inertia ratio, heights, gravity, and evaluation frequency). A regression test compares all four reconstructed stiffness entries and both diagonal mass entries against the independently recorded matrix values. This closes a provenance gap in the earlier root cross-check: the check now covers the transcription from notebook inputs through matrix assembly and then the characteristic polynomial. It remains an algebraic reproduction of the inherited formulas, not independent physical validation of those formulas.


## 14. PDE pipelay — contact traction direction and quadrature review flags

The inherited seabed function defines positive penetration as `k = d0/2 - z` and returns `sigma = -k0 e3`. The notebook's gravity vector is also `fe_g = -mp g e3`, so the global `e3` direction is upward under the notebook's own gravity convention. Consequently, `sigma` points downward for positive penetration. If `sigma` is intended to be the seabed reaction acting **on the pipe**, its direction would ordinarily oppose penetration and point upward; if it is instead the pipe-on-seabed traction, its opposite must be used in the pipe equilibrium. The current notebook does not resolve which body the traction represents, and `f7` is omitted from both active residuals. This is therefore a high-priority action/reaction sign question, not a safe one-line sign fix. Do not activate the term until the weak-form boundary traction and body convention are confirmed.

The element internal-force integrals in `static_solution` and `dynamic_func` use one-point Gauss integration (`n=1`) for `fun2_1` and `fun2_2`, while several mass, inertia, damping, gravity, and drag terms use two points (`n=2`). One-point integration may be exact for a restricted linearized integrand but is not generally exact for the notebook's nonlinear orientation/constitutive expressions. This is not proof of an error; it identifies quadrature-order sensitivity as a required convergence check before interpreting PDE solver outputs. No quadrature order was changed.


## 15. PDE pipelay — rigid-body kinematic identities

The reviewed notebook's pure kinematic helpers were isolated for algebraic regression checks (without executing notebook cells or the solver):
- `Ret_e_t(φ,θ,ψ)` is checked as a proper rotation matrix (`R.T @ R = I` and `det(R)=+1`) over representative angle triples.
- `dΠ(φ,θ,ψ,φ̇,θ̇,ψ̇)` is checked against the centered finite-difference directional time derivative of `Πe` for representative states and rates.

These tests pass for the inherited formulas and establish internal algebraic consistency of these helper functions only. They do not independently establish that the selected Euler sequence, the physical interpretation/frame of `Πe`, or its use in the pipe/vessel equations matches the cited governing formulation. No kinematic formula or engineering result was changed. The tests execute only the three extracted pure helper definitions; no notebook cell, static solve, or dynamic solve is run.


## 16. PDE pipelay — vessel Coriolis operator structure

The vessel model assigns the same local helper coriolis_matrix(M, nu) to both rigid-body and added-mass Coriolis terms, and dynamic_func evaluates both terms in the vessel acceleration balance. The helper constructs a 6×6 zero matrix and sets only L[1,5]=1 and L[2,4]=-1, then returns M @ (||nu|| L). This L is not skew-symmetric. For the inherited symmetric vessel mass matrices, the resulting combined operator is not skew-symmetric either; for the representative nonzero velocity vector [1, 2, 3, 0.1, 0.2, 0.3], the quadratic power nu.T @ C(nu) @ nu is nonzero (approximately 1.415e8 in the notebook's coefficient units).

For a conventional energy-preserving rigid-body Coriolis/centripetal representation, the matrix is normally skew-symmetric and therefore does no work (nu.T C(nu) nu = 0). The inherited implementation is therefore a **high-priority model-form concern**. The source labels the vessel model as based on Fossen MSS rig.m, but the notebook does not provide a derivation explaining this sparse operator or its intended approximation. This is not enough evidence to replace it with a textbook formula: the exact velocity ordering, frame, coefficient convention, and intended simplification must first be checked against the cited source. No Coriolis formula or vessel response was changed.

An isolated audit test also checks that the literal vessel MRB, MA, combined M, D, and G matrices are symmetric and positive definite (positive semidefinite for G) for the inherited coefficients. These matrix-property checks do not validate their hydrodynamic calibration or the dynamic equation as a whole.


## 17. PDE pipelay — bending-strain post-processing magnitude

The dynamic post-processing transforms the element moment vector into the local element frame, excludes component 0 (torsion), and labels the remaining two components as bending. The inherited expression then uses `np.max(ben0[1:])` and passes that signed scalar into the elastic bending-strain expression. This is not a magnitude operation: if both bending components are negative, the reported value can be negative; if the components are orthogonal and both nonzero, the largest component underestimates the resultant bending moment.

For an isotropic circular section, the outer-fibre elastic bending strain is based on the resultant of the two orthogonal bending moments, `sqrt(My**2 + Mz**2) * c / (E I)`. The isolated helper `engineering_validation/pde_bending.py` therefore returns the Euclidean resultant of the two transverse bending components. The reviewed notebook now uses that helper for its reported sagbend strain. This is a **post-processing correction only**: it does not alter the static equilibrium, dynamic residual, mass/stiffness/damping matrices, integration trajectory, or internal-force solution. It can change the reported strain magnitude and should be treated as a correction to the scalar response metric, not as solver validation.

Regression tests cover sign invariance, orthogonal resultant magnitude, invalid component count and non-finite values. The assumption that local component 0 is torsion and components 1–2 are the two bending axes follows the notebook's element moment vector convention; this mapping should still be checked against the source formulation before design use. No notebook was executed.


## 18. PDE vessel mass, damping and restoring matrix structure

A static extraction of the literal 6-DOF arrays in the reviewed notebook was checked independently of notebook execution. The inherited rigid-body mass `MRB`, added mass `MA`, combined mass `M=MRB+MA`, and linear damping `D` are symmetric and positive definite for the recorded coefficients. The restoring matrix `G` is symmetric positive-semidefinite and has three numerical zero eigenvalues. The checks are captured in `engineering_validation/vessel_matrix_diagnostic.py` and regression tests extract the actual literals from the reviewed notebook so that future coefficient edits are screened.

**Disposition:** no matrix coefficients changed. Symmetry/definiteness are necessary algebraic properties for the conventional interpretation of these matrices, but do not verify the source data, units, reference point, frame, coupling terms, physical damping law, or hydrostatic restoring derivation. The three zero eigenvalues in `G` are recorded, not automatically classified as an error: they require confirmation against the intended vessel DOFs and hydrostatic model. This remains source-level matrix screening, not numerical or physical validation.


## 19. PDE pipe distributed-mass interpolation and assembly — unresolved formulation concern

The reviewed notebook defines `fun1` translational inertia with the scalar interpolation product `(1-x_int)(1+x_int)/4`, i.e. the product of the two different linear shape functions `N1*N2`. It then integrates this once per node into an independent 6×6 block and solves `f1[j]` separately for each node; no off-diagonal inter-node mass blocks are assembled in this path. For a conventional two-node linear finite element with consistent mass, the element matrix instead contains diagonal integrals `∫N1² dx`, `∫N2² dx` and off-diagonal `∫N1N2 dx`; after exact integration these produce the familiar `h/6 [[2,1],[1,2]]` scalar coefficient matrix (times line mass and the relevant orientation/inertia terms).

This is a **material formulation concern**, not yet a safe-to-fix defect: the notebook may intend a particular diagonal/lumped or reduced-coordinate approximation, but no derivation or statement of that approximation is present alongside the implementation. The current expression alone does not demonstrate a conventional consistent mass assembly, and the per-node independent solve does not retain inter-node consistent-mass coupling. No mass coefficient, shape function, or solver equation was changed. Required evidence before correction: recover the weak form and interpolation basis, identify whether mass is intended to be consistent or lumped, establish the rotational inertia interpolation, then compare assembled total translational/rotational mass and rigid-body modes against an independent hand benchmark.


## 20. PDE pipe inertia — analytical two-node mass coefficient comparison

The previous review identified that `fun1` evaluates the product of linear shape functions `N1*N2` and contributes the resulting 6×6 block to each node's diagonal acceleration block. The exact scalar integral is `∫N1*N2 dx = h/6`. For a conventional two-node linear consistent mass element, however, the local scalar matrix is `m_line*h/6 [[2,1],[1,2]]`: each diagonal coefficient is `h/3`, and the inter-node coefficient is `h/6`. The inherited diagonal-only coefficient is therefore one-half of the consistent diagonal coefficient for an isolated element and contains no inter-node coupling. An isolated analytical reference and tests now quantify this difference; they do not execute the notebook.

This strengthens the earlier finding from a general concern to a **demonstrated difference from the conventional consistent-mass formulation**. It still does not prove the inherited solver is wrong, because the intended reduced/lumped approximation is undocumented. The implementation must not be replaced by a consistent mass matrix until the model's weak form, generalized coordinates, rotational inertia interpolation, and any deliberate diagonal approximation are recovered. No solver or notebook equation was changed.


## 21. PDE internal-force one-point Gauss rule — exact for the implemented integrand

The earlier quadrature note treated `n=1` in `fun2_1`/`fun2_2` as requiring convergence evidence. A closer source-level expansion shows that the current integrands are affine in the natural coordinate: the block `A=±I/h` is constant; the only natural-coordinate dependence is the linear factor `(1±xi)` in block `C`; and `ne(...)`/`me(...)` are evaluated from element-endpoint/midpoint quantities and do not depend on `xi`. One-point Gauss-Legendre on [-1,1] integrates any affine polynomial exactly. Therefore the current one-point rule is not, by itself, a quadrature-order defect for these two internal-force integrals, provided the implemented midpoint strain/curvature evaluation is the intended formulation.

**Disposition:** downgrade the specific concern about one-point quadrature for `fun2_1`/`fun2_2`; no code change. This does not resolve whether midpoint evaluation of `ne`/`me` is an adequate element formulation, nor does it apply to other nonlinear integrals in the notebook.


## 22. PDE vessel Euler kinematics and rotational inertia frame mapping

The reviewed notebook defines `R = Ry(theta) @ Rx(phi) @ Rz(psi)`. Its `Πe(phi,theta,psi)` is independent of `psi`; independent centered-difference evaluation confirms that `Πe @ [phi_dot,theta_dot,psi_dot]` equals the spatial angular-velocity vector associated with `Rdot @ R.T`, not the body-frame angular velocity. The notebook then rotates that vector with `R.T` in `body_frame_nu`, and forms the vessel generalized-coordinate Jacobian angular block as `R.T @ Πe`. Those transformations are mutually consistent under the stated convention. The analytic `dΠ` also matches the directional derivative of `Πe` with respect to `phi,theta`.

Added independent kinematic identity helpers and tests for rotation orthogonality/proper determinant, spatial angular-velocity mapping, and `dΠ` directional derivative; source-level checks ensure the reviewed notebook retains the audited convention. This is an algebraic consistency result only: it does not confirm that the convention matches the vessel data source, hydrodynamic coefficient reference frame, or structural model's global frame. No notebook equations were changed.


## 23. PDE vessel Coriolis operator — energy identity and formulation boundary

The reviewed source defines a velocity-independent sparse matrix
`L` with only `L[1,5]=1` and `L[2,4]=-1`, then computes
`C(M,nu)=M (||nu|| L)`. The same callable is assigned to both
`CRB` and `CA`, and the dynamic vessel balance adds
`CRB(MRB,nu) + CA(MA,nu)`.

For a symmetric mass matrix `M`, the scalar power delivered by this
operator is

`nu.T @ C @ nu = ||nu||/2 * nu.T @ (M @ L + L.T @ M) @ nu`.

Thus energy neutrality for every velocity requires the weighted
skew-symmetry identity `M @ L + L.T @ M = 0`; it is not enough that
the diagonal or sign pattern of `L` looks plausible. The inherited
`L` is not skew-symmetric, and the existing source-extraction regression
test confirms that the combined inherited operator has a nonzero
quadratic power for a representative nonzero `nu`. The test also
confirms a nonzero skew defect. This is a reproducible algebraic
counterexample to an unconditional energy-neutrality claim.

There is a second provenance issue: rigid-body and added-mass Coriolis
terms are assigned the same generic function, differing only in the
matrix argument. In a conventional marine-craft formulation, these
terms are derived from their respective momentum/mass representations;
their entries depend on the ordering of translational/angular velocity,
the reference point, and whether coefficients are expressed in body
coordinates. A sparse template multiplied by `||nu||` is not shown to
follow either derivation. The current notebook also uses non-diagonal
mass coupling terms, so replacing `L` with an arbitrary skew matrix
would not establish the correct physical Coriolis/centripetal vector.

**Disposition:** confirmed energy-identity violation for the tested
inherited coefficients and velocity; high-priority formulation defect
candidate. It is not yet a safe solver correction because the exact
MSS source version, velocity ordering, reference origin, and coefficient
convention have not been recovered. Do not merely antisymmetrize `L`,
force `C` to be skew, or substitute a textbook formula. The safe
next action is to recover the cited Fossen MSS vessel implementation
and compare the rigid-body and added-mass momentum derivations term by
term against the notebook's `MRB`, `MA`, and `nu` ordering.

No Coriolis coefficient, equation, solver trajectory, or reported
engineering result was changed. The regression test records the defect
signal only; it does not validate a replacement model.


## 24. PDE vessel Coriolis — source-backed correction in the reviewed copy

The earlier sparse operator finding is now resolved in the **isolated reviewed notebook copy only**. Source recovery found the official Cybergalactic MSS implementation at `LIBRARY/modeling/m2c.m` (blob `ecee098a37e5d0365fc30baa9be150b804c1b015`). Its documented 6-DOF input ordering is `[u,v,w,p,q,r]`; it explicitly gives `CRB=m2c(MRB,nu)` and `CA=m2c(MA,nu)`. The semisubmersible parameter generator `CRAFT/SHIP/models/semisubModels/rig.m` supplies the corresponding `MRB` and `MA` matrices (blob `5c733f02e1e1074158495bb5f4095b7c57f00c16`).

The reviewed notebook's `coriolis_matrix(M,nu)` was changed from the sparse norm-scaled template to a direct Python transcription of MSS `m2c`:
- symmetrize the supplied inertia matrix as in the source;
- partition it into `M11`, `M12`, and `M22`;
- compute linear and angular momenta `p1=M11 nu1+M12 nu2` and `p2=M12.T nu1+M22 nu2`;
- assemble the block matrix from the skew-symmetric cross-product matrices of `p1` and `p2`.

The reviewed copy continues to call the function separately with `MRB` and `MA`, as the MSS documentation prescribes. Regression coverage now independently transcribes the source algorithm and checks both mass contributions against it, verifies skew-symmetry and zero quadratic power for each, rejects invalid shapes/non-finite inputs, and guards against reintroduction of the sparse template.

**Scope and change control:** this is a source-backed correction to the reviewed copy, and it will change the vessel Coriolis force and therefore can change subsequent vessel response if/when the notebook is run. The inherited original notebook and original source remain untouched. No notebook was executed and no response was recomputed. Before any design use, confirm that the notebook's vessel coefficient arrays are from the same MSS rig model revision and that the documented body velocity ordering/reference point is maintained throughout the vessel boundary equation. This is not a full solver validation or engineering sign-off.

Source references:
- MSS `m2c.m`: https://github.com/cybergalactic/MSS/blob/ecee098a37e5d0365fc30baa9be150b804c1b015/LIBRARY/modeling/m2c.m
- MSS semisubmersible `rig.m`: https://github.com/cybergalactic/MSS/blob/5c733f02e1e1074158495bb5f4095b7c57f00c16/CRAFT/SHIP/models/semisubModels/rig.m


## 25. PDE seabed penalty law — piecewise regularity and assembly audit

The reviewed notebook defines `phi(x,y,z)=[x,y,z]`, `e3=[0,0,1]`, and
`k=d0/2-z`. The scalar penalty magnitude is zero for `k<0`, quadratic
for `0<=k<=d0/20`, and linear beyond that transition; the force vector
is `sigma=-k0 e3`. Under the notebook's apparent seabed datum `z=0`,
this activates when the pipe centreline lies below one pipe radius above
the datum. This geometric interpretation still depends on confirming the
vertical datum and seabed elevation used by the input geometry.

An isolated diagnostic helper now reproduces the inherited scalar law
without wiring it into either residual. Algebraically, the two branches
meet at `k=d0/20` with `k0=0.25 ||fe_g||`; their first derivatives also
match at `10 ||fe_g||/d0`. The law is therefore C1 at the branch join,
nonnegative and monotone for nonnegative penetration when `d0>0` and
`||fe_g||>=0`. Tests cover these properties and invalid parameters.

The assembly issue remains independently confirmed: `f7` is evaluated
only for node `j=0`, with the upper/interior entries set to zero, and is
commented out of both static and dynamic `f_sum`. Thus this penalty
reaction currently has no effect on either solved equilibrium or dynamic
acceleration. The source reveals the intended force direction and a
plausible geometric activation measure, but it does not by itself prove
the weak-form sign, whether contact is intended as a boundary nodal force
or distributed support, or the appropriate static/dynamic inclusion.

**Disposition:** no contact term was enabled and no residual sign changed.
The next required evidence is the governing variational statement/contact
boundary condition, seabed datum/elevation, and a one-element virtual-work
sign check. Only then can the contact contribution be assembled safely.


## 26. PDE static equilibrium solver — convergence flag versus residual acceptance

The reviewed copy calls SciPy `root(..., method="lm")` with tight `xtol`/`ftol`, checks `success` and finiteness, then prints `||root_.fun||_2`. It does not enforce an engineering acceptance limit on the final residual. Levenberg–Marquardt can terminate at a least-squares stationary point with nonzero residual; a successful optimizer termination is therefore not, by itself, proof that the nonlinear equilibrium equations are satisfied.

The residual is a flattened nodal vector containing translational force and rotational moment components. A raw Euclidean norm combines different physical units and cannot be assigned a universal acceptance threshold without component-wise characteristic scales and an approved tolerance. Choosing an arbitrary threshold here could falsely accept or reject an equilibrium.

Added an isolated `equilibrium_residual_metrics` helper. It reports raw L2/L-infinity norms, remains `REVIEW_REQUIRED` unless characteristic scales are supplied, and only returns PASS/FAIL when both positive scales and an explicit acceptance tolerance are supplied. It is not wired into the solver and does not change its stopping criteria or state.

**Disposition:** confirmed verification gap, not a proven bad equilibrium solution. Before interpreting `root_.success` as static equilibrium, define physically justified force/moment residual scales and an acceptance criterion from the governing model/design basis. No root solver settings or engineering results changed.


## 27. Static pipelay roller-friction recurrence — external model-form cross-check

A targeted literature search was made for the inherited finite-friction roller recurrence. The closest directly relevant published models located do **not** reproduce the same closed-form recurrence:

- Zan et al. (2018), *Numerical Simulations of Dynamic Pipeline-Vessel Response on a Deepwater S-Laying Vessel*, describes discrete roller support/contact and models the roller reaction through a linear contact stiffness law based on pipe diameter and surface separation (Eq. 33). The paper also includes roller reactions in the coupled vessel/pipeline force balance and reports comparison against OrcaFlex. DOI: https://doi.org/10.3390/pr6120261
- Liang et al. (2018), *Study on the contact behavior of pipe and rollers in deep S-lay*, develops a refined finite-element contact model for pipe/roller contact and compares roller-force distributions with commercial design software. DOI: https://doi.org/10.1016/j.apor.2017.12.007

These papers support the importance of unilateral/contact-state and reaction-force treatment in S-lay roller modeling. They do **not** prove that the inherited static capstan-like recurrence is wrong, because the formulations, discretization, contact assumptions and solver scope differ. They also do not independently establish the sign or denominator of the inherited friction term.

Disposition:
- Keep the inherited recurrence unchanged.
- The independent zero-friction quadrature benchmark remains valid only for the `mu=0` limit.
- The finite-friction formula remains **not verified** until a free-body derivation is produced for the exact assumed arc geometry, distributed-load direction, normal reaction, sliding direction and roller-contact state, followed by a numerical benchmark against that derivation.
- Do not use the legacy friction formula as a verified design basis based solely on the cited papers.


## 28. Static pipelay touchdown catenary — independent analytical identity

The lay-off/touchdown expressions in the live static-pipelay tool were re-derived under the explicit assumptions of a uniform positive submerged line weight, a perfectly flexible catenary, a horizontal tangent at touchdown, and a lay-off tangent angle measured from the horizontal:

- Catenary parameter: `a = H/w`.
- At tangent angle `theta`: `T = H sec(theta)`.
- Vertical rise from touchdown: `dz = a (sec(theta)-1)`.
- Therefore `T(1-cos(theta)) = w dz`, `H = T cos(theta) = T - w dz`, and touchdown radius `R_TD = H/w = a`.

An independently coded helper `engineering_validation/catenary_sagbend.py` computes the same state from the catenary parameterization, including horizontal offset and arc length. Tests compare its result against the inherited closed-form lay-off expressions and verify the catenary identities.

**Scope:** this confirms algebraic equivalence of the lay-off/touchdown subproblem under the stated assumptions. It does not validate whether the notebook's `thetaLO`, vertical datum, effective submerged weight, pipe bending stiffness, touchdown boundary conditions, or actual suspended-pipe model satisfy those assumptions. The helper is diagnostic only and is not wired into the solver. No engineering output or formula changed.


## 29. Monopod soil-fit frequency dependence — conditional nonlinear eigenfrequency diagnostic

The inherited notebook evaluates both empirical soil-fit coefficients at a fixed 1.24 rad/s, then solves the generalized characteristic equation for two modal frequencies. A separate diagnostic was added to answer a narrower mathematical question: *if* the notebook's stated empirical fits are intended to be evaluated at the unknown modal circular frequency, what roots follow from the same displayed matrix formula?

Using the literal notebook coefficients and matrix assembly, the scalar equation `det(K(omega)-omega^2 M)=0` was solved only over the common positive empirical-fit domain `0 <= omega < min(1/0.0318, 1/0.137) = 7.29927 rad/s`. The conditional roots are approximately **1.239996 rad/s** and **2.591554 rad/s**. The inherited frozen-coefficient result for the second mode is approximately 2.7307 rad/s; the conditional second root is about 5.10% lower.

Added `engineering_validation/monopod_frequency_dependent.py` and tests. The helper normalizes the determinant residual by the squared Frobenius norm and uses bracketed scalar root finding. It is a diagnostic only and is not connected to the reviewed notebook or app.

**Critical limitation:** this calculation assumes the empirical coefficients are functions of the unknown modal frequency and that the notebook's matrix assembly remains the intended physical formulation. The source calibration, generalized-coordinate definitions, matrix symmetry/coupling and soil impedance derivation are still unverified. Therefore these roots are conditional mathematical results, not corrected natural frequencies or design values. The inherited results remain unchanged.


## 30. PDE seabed penalty direction — reconciled with the source coordinate convention

A source-backed coordinate reconciliation resolves the apparent direction concern recorded during the first pass:

- The reviewed notebook's initial catenary has `z=0` at touchdown and positive `z) toward the vessel; its gravity vector is `fe_g=[0,0,-m_p g]`. Thus the notebook uses positive z upward.
- The source formulation by Jensen et al. (2010), *A nonlinear PDE formulation for offshore vessel pipeline installation*, defines the inertial frame with `e3` directed downward in Fig. 1 and gives the seabed penetration as `k=u^T e3+d0/2`, with the resistance vector `r_e=k_s(k)e3` (Section 2.6, Eq. 38). DOI: https://doi.org/10.1016/j.oceaneng.2009.12.009
- Under the coordinate transformation `e3_source_down = -e3_notebook_up`, the notebook's scalar `k=-z+d0/2` matches the source penetration definition, and its `sigma=-k0 e3_notebook_up` is exactly `r_e=+k0 e3_source_down`.

The vector is therefore **not evidence of a sign error**; the apparent mismatch came from comparing formulas written in opposite vertical-axis conventions. The source PDE places `-r_e` in the external-force resultant. The notebook's dynamic acceleration assembly has an outer negative sign and adds the candidate `f7` inside the parenthesized force sum, which is algebraically consistent with subtracting this resistance vector if the rest of the weak-form mapping is as transcribed.

The remaining confirmed implementation issue is that `f7` is currently commented out of both static and dynamic residual assembly. Whether that omission is intentional still requires a complete weak-form and boundary-condition audit. No sign was flipped and no contact term was activated.


## 31. PDE seabed interaction — governing-source mapping and residual omission

The source paper (Jensen et al., 2010, DOI 10.1016/j.oceaneng.2009.12.009) provides a direct model-form reference for the notebook's seabed penalty:
- Eq. (31) places the seabed resistance `r_e` in the external resultant as `-r_e`.
- Section 2.6 / Eq. (38) defines `r_e=k_s(k)e_3`, with penetration `k=u^T e_3+d_0/2) and a piecewise C1 nonlinear spring.
- The energy expression in Eq. (70) includes the contact potential `∫_0^k k_s(x) dx`; Eq. (74) includes its rate `r_e·u_dot`.

The reviewed notebook's scalar law has the same piecewise structure and coefficients. Its vertical coordinate is reversed relative to the paper's Fig. 1: the source frame's `e_3) is downward, while the notebook's z is positive upward. Under `e3_source=-e3_notebook`, the notebook's `k=-z+d0/2` and `sigma=-k0 e3_notebook` map to the source's `k=u·e3_source+d0/2` and `r_e=k_s e3_source`. This resolves the apparent sign discrepancy.

However, the notebook computes `f7` only at the lower boundary node, sets it to zero at all other nodes, and comments it out of both static and dynamic residual assembly. The corresponding contact potential is therefore also absent from the implemented discrete residual/energy path. This is a confirmed code fact and a model-form gap relative to the cited source formulation **if** the reviewed notebook is intended to implement that full seabed-contact model.

No force was inserted. To determine the correct discrete implementation, derive the weak-form boundary/contact contribution for the notebook's chosen contact domain, decide whether contact is a point boundary reaction or a distributed per-length interaction, and verify action/reaction plus energy consistency before enabling any term.


## 32. PDE vessel restoring boundary — source-model comparison

Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, includes the vessel hydrostatic restoring term in the low-speed vessel equation (Eq. 41) and derives heave/roll/pitch restoring components in Section 2.7.2 (Eqs. 57–63). The reviewed notebook similarly constructs `g_eta=T.G@eta) at the vessel boundary.

The code path differs between static and dynamic stages:
- Static equilibrium computes `g_eta` relative to the prescribed catenary reference but comments it out of `F_body`.
- Dynamic vessel boundary includes the incremental `g_eta` relative to the converged static root state.

This is a confirmed source-code difference and a potential model-form omission if the static solve is intended to allow the vessel boundary to move under the same hydrostatic restoring model. It is not automatically a defect if the static stage intentionally prescribes/fixes the vessel pose and only the dynamic stage permits perturbations about the solved state.

Before changing the static residual, establish whether the upper boundary's static pose is prescribed or free, define the restoring reference/equilibrium pose, and map the source vessel restoring force into the notebook's generalized coordinates. Then verify static force balance and zero initial dynamic acceleration with consistent reference states. No `g_eta` term was enabled.


## 33. PDE seabed contact potential — energy consistency of the scalar spring law

Following the contact potential in Jensen et al. (2010), Eq. (70), added `seabed_penalty_potential(k,d0,||f_g||)=∫_0^k k_s(x)dx` to the isolated diagnostic module. Its analytical derivative is the existing penalty magnitude `k_s(k)` in both branches and at the C1 transition. Regression tests compare a central finite-difference derivative to the force magnitude, and check nonnegative monotone potential plus invalid-input rejection.

This verifies that the isolated scalar spring law admits the expected conservative potential. It does **not** prove that the notebook assembles the contact term in its residual or energy balance: `f7` remains omitted, and the correct discrete contact domain/weak-form contribution remains open. The potential helper is not wired into the solver; no result changed.


## 34. Static pipelay touchdown stress interaction — plane-stress invariant check

The live static-pipelay tool evaluates the touchdown equivalent stress using `σ_vm = sqrt(σ_axial² + σ_hoop² - σ_axial σ_hoop)` at both extreme bending fibres, then takes the larger value. This is the zero-shear plane-stress von Mises invariant. An isolated helper `engineering_validation/pipelay_stress_diagnostic.py` adds the full `+3τ²` term for independent reference and tests the zero-shear limit, both bending fibres, and non-finite rejection.

This confirms the algebraic interaction formula only. The live tool supplies no shear component to this check; the adequacy of neglecting shear, the external-pressure stress model (including use of `Dhyd` in the axial pressure term), coating/load transfer, residual stress, ovalization and applicable installation acceptance criteria remain unverified. The helper is not wired into the solver; no stress result changed.


## 35. PDE lower-end kinematic boundary — explicit dynamic clamp

The governing source states that the pipe is clamped at the seabed, with u(0,t)=0 and R(0,t)=I (Jensen et al., 2010, Eq. 39). The static residual enforces the lower node's six coordinates against the prescribed reference. In contrast, the inherited dynamic ODE included node 0 in the integrated state vector but did not explicitly constrain its six coordinate rates and six velocity rates. The node had no internal force terms and its f7 term was omitted; zero initial velocity could make it appear stationary, but this did not structurally enforce the Dirichlet boundary.

Added `engineering_validation/pde_boundary_conditions.py` with `enforce_fixed_node_derivative(rhs, node_count, node_index=0)`. The reviewed notebook now applies it to the dynamic right-hand side, zeroing the twelve derivative entries belonging to node 0 (six coordinate derivatives and six velocity derivatives). This is a source-backed boundary-condition correction; it does not change the remaining node equations, mass matrix, material constitutive law, loads or time integrator. Tests cover block indexing, preservation of unconstrained nodes, input non-mutation and invalid inputs. The notebook was not executed.

### Scope distinction: clamp versus distributed seabed contact

The source paper's nonlinear seabed spring acts on pipe sections in contact with the seabed (Eqs. 31 and 38), whereas Eq. 39 separately fixes the lower endpoint. In this reviewed notebook, only node 0 receives f7 evaluation; all interior-node f7 entries are zero. The endpoint clamp is now explicitly enforced, but no distributed contact is represented along a laid pipe segment. If the intended physical scope is only the suspended span attached at a fixed touchdown point, this may be a deliberate boundary idealization. If the pipe is allowed to rest on the seabed over a finite length, a distributed contact domain and consistent weak-form contribution remain a model-form blocker.

### Scope distinction: static pipe preload versus coupled vessel equilibrium

The static upper-boundary residual currently applies the prescribed wrench `[Fx_0,0,0,0,0,0]` and excludes the computed `g_eta`. It therefore solves the pipe static balance under a prescribed vessel-end surge wrench; it does not solve the vessel's full hydrostatic equilibrium together with the pipe. The dynamic boundary then adds incremental vessel restoring about the static pipe solution. This can be a deliberate staged/preload model, but the app/report must label it accurately and must not claim a coupled static vessel equilibrium unless a vessel force-balance solve is added and validated.


## 36. Quacking Dolphin live tool — canonical solver path and force-unit contract

A source-level trace found that the Streamlit/LangGraph tool in
`ocean_intella/quacking_dolphin/logic.py` contained a second inline copy of
the static pipelay equations. The repository already had a reviewed adapter
that validates inputs, calls the inherited canonical solver, rejects
non-finite/negative outputs, and converts its returned force from kN to
tonne-force. Maintaining two equation copies created a concrete drift risk:
the live agent could diverge from the solver used by the reviewed GA and
independent audit tests.

The live tool now constructs the shared `StaticPipelayInputs` object and calls
`run_validated_static_pipelay`. It returns both `top_tension_kN` and
`top_tension` with the explicit unit `tonnef`, along with the adapter's
preliminary-only assessment status. The inline duplicate geometry, tension,
and stress equations were removed from the agent tool; the canonical legacy
solver and its equations were not modified.

Regression source guards were updated to inspect the canonical solver for
catenary and stress identities and to require the live tool's adapter
delegation and unit labels. Two additional source-guard tests cover this
integration.

**Disposition:** this is an application architecture/unit-contract correction,
not a new engineering-model validation. It removes duplicate implementations
and centralizes preflight/conversion, but it does not validate the inherited
finite-friction recurrence, stress/pressure assumptions, catenary scope, or
installation allowables. No notebook was run and no solver output was
recomputed. The application remains **NOT READY** for user testing until the
remaining engineering gates are closed and final-head CI plus controlled
preview smoke testing pass.


### Static pipelay roller recurrence — denominator conditioning and direction sensitivity

The inherited recurrence denominator is (D=1-\mu\sin((\phi_1-\phi_2)/2)). An isolated diagnostic now reports (D) and (1/D), since this factor directly multiplies the numerator in the recurrence and can amplify the computed tension as it approaches zero from above. It preserves the caller's angle order: reversing the angle pair changes the denominator to (1+\mu\sin((\phi_1-\phi_2)/2)), so the two directions are not algebraic reciprocals in general. This is a property of the written expression, not proof of an error; whether the asymmetry is physically correct depends on the original contact/friction derivation and the definition of positive sliding direction. The helper applies no arbitrary conditioning threshold and does not modify or replace the legacy solver. Tests verify both angle orders, limiting cases and non-positive-denominator rejection. Finite-friction model validity remains **OPEN**.

## Catenary diagnostic floating-point domain hardening — 2026-12-15

The isolated flexible-catenary diagnostic previously evaluated `sec(theta)-1` directly. For small positive angles this subtracts nearly equal floating-point values and can lose significant precision or round the denominator to zero. It also formed `tan(theta)` as an intermediate near the vertical-tangent limit.

The helper now evaluates `1-cos(theta)=2 sin²(theta/2)`, uses `a=dz cos(theta)/(1-cos(theta))`, and evaluates `asinh(tan(theta))` through the equivalent logarithmic identity `log((1+sin(theta))/cos(theta))`. It rejects angles whose denominator is no longer numerically resolvable and rejects any non-finite output rather than returning inf/nan.

Regression coverage includes a small-angle reference, a near-vertical tangent, under-resolved angle rejection, overflow rejection, and malformed input. This hardens the isolated diagnostic only; it does not change or execute the inherited pipelay solver, validate its angle/datum assumptions, or close the finite-friction/contact/stress model questions. **Application remains NOT READY for user testing.**


### Finite-friction roller recurrence — algebraic decomposition and unresolved derivation

The canonical solver defines its one-step update as

\[
T_2 =
\frac{
T_1 + Rw\left[\mu(\sin\phi_1-\sin\phi_2)
                 +\cos\phi_2-\cos\phi_1\right]
}{
1-\mu\sin\left((\phi_1-\phi_2)/2\right)
}.
\]

This is obtained by simplifying the source expression literally; it is not an independently derived contact law. The numerator separates into the incoming tension, a gravity/arc term, and a friction-dependent term. The denominator introduces an additional angle-order-dependent amplification. In the zero-friction limit, the update reduces to
\[
T_2=T_1+Rw(\cos\phi_2-\cos\phi_1),
\]
which is consistent with the separately checked frictionless arc-weight increment for the solver's angle convention.

This algebraic limit is necessary but not sufficient evidence for finite-friction validity. The source available in the repository does not establish whether the rational denominator represents a particular integration/discretization of distributed Coulomb friction, how the normal reaction is defined, whether pipe self-weight is included in that normal reaction, or which sliding direction is assumed. Reversing the angle order changes both the friction numerator term and denominator; the recurrence is therefore not direction-symmetric. No replacement law, sign change, or numerical coefficient adjustment is justified without the underlying derivation and boundary/contact convention.

**Disposition:** retain the inherited recurrence unchanged and label its finite-friction result unverified. The next evidence required is a source-backed free-body derivation for the curved roller/stinger segment, including tangent/normal sign convention, contact reaction, sliding direction, and the discretization step used to obtain the rational update. The existing denominator diagnostic is only a conditioning screen; it does not validate this derivation. No solver or notebook execution was performed.


## 37. PDE seabed-contact vertical convention — source-backed coordinate reconciliation

The vertical signs in the reviewed notebook were compared directly with Jensen et al. (2010), *A nonlinear PDE formulation for offshore vessel pipeline installation*, Ocean Engineering 37, 365–377, DOI: 10.1016/j.oceaneng.2009.12.009. The paper defines the spatial-frame seabed penetration as `k_paper = u^T e3_paper + d0/2` and the seabed spring reaction as `r_e = k_s(k) e3_paper`. Its submerged restoring load is likewise directed along the paper's positive vertical basis, with effective mass per unit length `(m_P - rho_w A)`.

The reviewed notebook uses the opposite vertical basis for its scalar z coordinate. Its catenary depth is positive in the notebook's z coordinate, while `fe_g = [0, 0, -mp*9.81]`; its penalty uses `k = -z + d0/2` and returns `-k0*[0,0,1]`. The sign mapping `e3_paper = -e3_notebook` makes the penetration scalar, restoring-load direction and seabed-reaction direction algebraically consistent with the paper. The notebook's `mp` is explicitly labelled as *submerged pipe weight* [kg/m], so it appears intended to represent the effective submerged mass per length rather than dry mass; this interpretation still needs confirmation against the upstream pipe-property calculation.

**Disposition:** the apparent vertical sign reversal is explained by an opposite vertical basis, so it is not by itself evidence of a sign defect. This resolves only the coordinate-sign ambiguity. It does **not** close the separate assembly issue: the notebook evaluates `f7` only at the lower node, appends zero contact force at all other nodes, and comments the `f7` contribution out of both static and dynamic residuals. The paper's weak-form energy includes the seabed spring potential integrated over the pipe domain (Eq. 70), and Eq. 38 describes contact on the pipe section that is in contact with the seabed. Thus a finite laid/contacting length requires distributed activation and a consistent weak-form contribution. If the notebook intentionally models only a suspended span with a fixed touchdown endpoint, that reduced scope must be explicitly stated and independently justified; it must not be described as the full distributed-contact Jensen model.

The source basis for this comparison is the paper's reference-frame definition (Sec. 2.2), submerged restoring term (Eq. 33), seabed interaction law and penetration definition (Eq. 38), and potential-energy expression (Eq. 70). The paper PDF is available at https://www.fossen.biz/publications/2010%20Jensen%20et%20al%20JOE.pdf. No notebook, solver, or simulation was executed, and no force term was enabled.


## 14. PDE pipe distributed-mass input — independent bare-pipe consistency check

The reviewed PDE notebook declares `mp = 125.90` with the comment “submerged pipe weight” and units `[kg/m]`. It then uses `mp` both in the gravity load `fe_g = [0, 0, -mp*9.81]` and in the pipe translational/rotational inertia terms. The units and usage therefore indicate a mass per unit length, not a force per unit length; the comment is imprecise.

A narrow independent check was added in `engineering_validation/pde_submerged_mass_audit.py`. For the reviewed geometry `d0=0.762 m`, `dI=0.696 m`, water density `qw=1025 kg/m³`, and an explicitly assumed bare steel density `7850 kg/m³`:

- steel annular area = 0.07557729447 m²;
- steel mass = 593.28176157 kg/m;
- displaced external water mass = 467.43764947 kg/m;
- bare-pipe effective submerged mass = 125.84411210 kg/m;
- notebook value = 125.90 kg/m, a relative difference of approximately 0.0444%.

The close match is a strong numerical consistency clue that `mp` may represent bare steel mass minus external buoyancy for this section. It is **not proof of upstream provenance**: the notebook does not show where 125.90 was constructed, and the comparison assumes bare steel, no coating, no internal contents, no marine growth, and no hydrodynamic added mass. The value must be traced to its original pipe-property/load definition before it is accepted as the correct structural inertia and submerged weight for the modeled configuration.

Added focused tests for the reference arithmetic, mismatch disposition, geometry/density domain, non-finite values, and invalid submerged-mass domains. The helper is not wired into the notebook or solver and does not change `mp`, any mass matrix, load, or engineering output. The notebook remains unexecuted.


## 15. PDE pipe mass versus submerged-weight load path — distinct physical quantities

The mass consistency check in Section 14 raises a more important model-form question. The same notebook variable `mp` is used in both:

- gravity loading, `fe_g = [0, 0, -mp*g]`; and
- the pipe inertia terms `J_t_rho`, `I1`, `I2`, and `I3`.

If the numerical match in Section 14 means `mp` is **steel mass minus displaced-water mass**, it is an effective submerged mass/weight basis suitable for a net static gravity-minus-buoyancy line load under the stated bare-pipe assumptions. It is not, by itself, the physical structural mass per unit length for the pipe's inertial matrix. Structural inertia normally uses the actual pipe/coating/content mass, with hydrodynamic added mass treated separately where applicable.

Conversely, if `mp` is intended to be actual structural mass per unit length for the inertia matrix, then using `mp*g` alone as the submerged gravity load omits the displaced-water buoyancy term (unless buoyancy is accounted for elsewhere, which is not evident in the reviewed load path).

Thus a single `mp` cannot be accepted as both structural inertial mass and net submerged weight without a documented modeling assumption or separate derivation. Required resolution is to trace the original input and separate, as applicable, (1) structural mass per length, (2) displaced-fluid buoyancy, (3) hydrodynamic added mass, and (4) any internal contents/coating contributions. Added mass must not be conflated with static buoyancy.

No values or solver terms were changed. This is a model-form blocker, not a conclusion that a particular replacement value is correct. The notebook remains unexecuted.


## 38. Three-leg jack-up — corrected wave-to-Morison transfer derivation

The initial dimensional screen correctly identified that the inherited `G_omega2` is not a force-per-wave-elevation transfer, but its interpretation is now made more precise.

For a fixed vertical circular member under linear Airy waves, the horizontal particle-acceleration amplitude per unit surface-elevation amplitude is
`omega^2 cosh(k(z+h))/sinh(kh)`. The Morison inertia force per unit member length is
`rho C_M (pi D^2/4) * particle_acceleration`. Integrating over the full water column gives:

`H_F_eta(omega) = N rho C_M (pi D^2/4) omega^2/k`

because
`integral[-h,0] cosh(k(z+h))/sinh(kh) dz = 1/k`.

For the deep-water limit, `k=omega^2/g`, so:

`H_F_eta = N rho C_M (pi D^2/4) g`.

This is a force-per-wave-elevation transfer with units `lb/ft` in the notebook's FPS basis. It assumes constant diameter and `C_M`, full-depth member exposure, vertical members, fixed structure, and coherent in-phase force on all `N` legs. If leg positions create material phase differences, the leg contributions require their spatial phase factors rather than simple multiplication by `N`.

The reviewed notebook's
`G_omega2 = (3*pi/8 * (rho_g/g) * D**2 * CM)**2`
uses mass density but lacks the acceleration factor required to produce force per elevation. It also contains a factor `1/2` relative to the three-leg transfer per unit surface elevation derived above. That half-factor could correspond to converting wave height to amplitude, but the input `S_eta` is already a surface-elevation spectrum; it must not be inserted again without an explicit change of spectral variable. Under the stated full-depth/deep-water assumptions, the current coefficient is therefore not the required transfer function.

The PM spectrum form itself is not rejected on the basis of `Hs_m` being in metres while `g` is in ft/s²: `B=3.11/Hs_m**2` is a time-to-the-minus-fourth parameter, and `A=0.0081*g**2` gives an elevation spectrum in the selected length unit squared times seconds. The source describes the PM angular-frequency spectrum and its coefficients in Eqs. (6)–(8). The remaining spectral-convention issue is the notebook's leading factor `2` in the variance integral. The cited spectral construction gives harmonic amplitude `A_k=sqrt(2 S(omega_k) Delta omega)`, while the variance contribution of each cosine component is `A_k**2/2=S Delta omega`; for that one-sided convention the variance is `integral S(omega) d omega`, not `integral 2 S(omega) d omega`. The notebook must document a different two-sided convention if the factor 2 is retained.

For the SDOF platform model, the consistent chain is:

`S_x(omega) = |H_F_eta(omega) / (k1 - m omega**2 + i c1 omega)|**2 S_eta(omega)`

`sigma_x**2 = integral[0,infinity] S_x(omega) d omega`

The current finite band `0.16–1.6 rad/s` still requires tail/convergence checks. The conversion `v=3 sigma` is a three-standard-deviation response estimate, not a deterministic maximum. The later division `k1*v/3` assumes `k1` is the global platform stiffness and that total base shear is shared equally by three legs; the notebook does not document either assumption. The `265 ft` moment arm also needs a structural load-path reference.

Added `engineering_validation/jackup_spectral_transfer.py` as an isolated reference implementation of the integrated Morison inertia transfer and the SDOF complex transfer. Tests cover the analytical depth integral, the deep-water limit, dynamic-stiffness form, and invalid input rejection. It is not wired into the notebook. No jack-up response was recomputed and no inherited formula or result was changed.

## 39. Fixed-leg platform — response peak semantics and requested time horizon

The reviewed fixed-leg notebook evaluates `for t in range(int(30/0.2))`, which produces 150 samples from 0.0 through 29.8 s. The nominal 30 s endpoint is not evaluated. This is a deterministic sampling-range fact; it does not establish that the response has converged or that the missing endpoint changes the reported peak.

The same loop updates `max1=max(max1,xi1)` and `max2=max(max2,xi2)`, then reports `abs(max1)` and `abs(max2)`. This computes the magnitude of the largest signed (positive) sample, not the maximum absolute response over the full time history. If the intended metric is peak displacement magnitude, a larger negative excursion can be missed. If the intended metric is the largest positive excursion, the existing operation is consistent but should be labelled accordingly.

**Disposition:** medium-priority post-processing clarification. Confirm whether the reported response is a positive peak or an absolute peak, then define the time grid to include the requested final time if 30 s is the intended horizon. No time history was executed, no peak value was recomputed, and no reviewed or original notebook was modified.

## 40. Fixed-leg platform — modal normalization, wave-frequency load projection, and physical reconstruction

The reviewed notebook's generalized eigenproblem is `(K - omega_r**2 M) phi_r = 0`. Its mass-normalization procedure divides each mode by `sqrt(phi_r.T M phi_r)`. For symmetric positive-definite `M` and symmetric `K), the two modes are mass-orthogonal; this normalization is therefore mathematically appropriate when the off-diagonal modal mass is zero (or numerically negligible). The intended checks are `Phi.T M Phi = I` and `Phi.T K Phi = diag(omega_r**2)`. Added `engineering_validation/fixed_leg_modal_audit.py` to provide independent normalization, generalized-force projection, and reconstruction references, with regression tests against the notebook's stated `M` and `K`.

A material source defect was found in the load path. The notebook defines the physical wave angular frequency as `omega=0.408 rad/s` (consistent with `2*pi/T` for `T=15.4 s`), and the wave-acceleration helper `du(z,t,omega)` uses that frequency and its second harmonic. However, the two physical force components `p1` and `p2` were evaluated by passing the two structural natural frequencies `omega1` and `omega2` into the wave-kinematics function. This means the two components of one physical load vector were being generated from different artificial wave frequencies. The modal forcing must instead be `Q_r(t)=phi_r.T @ P(t)`, where the same physical load vector `P(t)=[p1(t),p2(t)]` is used for every mode and is generated at the actual wave frequency.

A second source defect occurred after modal convolution. For mass-normalized modes, the physical displacement vector is `q(t)=Phi @ eta(t)`, where `eta=[eta1,eta2]` contains modal coordinates and the columns of `Phi` are the mode shapes. The inherited expressions `x1.T @ [y1,y2]` and `x2.T @ [y1,y2]` do not perform that reconstruction: they mix components of each mode vector with the two modal coordinates. The reviewed notebook was corrected to form `physical_response = X * Matrix([y1,y2])` and read the two physical DOFs from that vector.

**Safe reviewed-copy corrections made:** all three wave-load evaluations now use the declared wave frequency `omega`; modal response reconstruction now uses the mode matrix `X`. The original notebook remains untouched. The reviewed notebook's previous outputs were cleared, and the notebook was not executed. New source regression tests require the common wave frequency and correct `Phi @ eta` reconstruction. Numerical helper tests check mass normalization, force projection, and reconstruction identities.

**Still open:** confirm that the two modal damping ratios `zeta1,zeta2` represent a valid classical/proportional damping approximation; verify the physical meaning and units of `p1,p2` and their force integration limits; check whether the wave-load phase factors across the structural members are negligible; and correct the peak-response tracking/time-grid semantics from Section 39. The current notebook contains only the inertia component of Morison loading in `q_`; omission of drag must be an explicit modeling scope decision, not assumed valid for all sea states. No response history or engineering result was recalculated.
## 39. Fixed-leg platform — response peak semantics and requested time horizon

The reviewed fixed-leg notebook evaluates `for t in range(int(30/0.2))`, which produces 150 samples from 0.0 through 29.8 s. The nominal 30 s endpoint is not evaluated. This is a deterministic sampling-range fact; it does not establish that the response has converged or that the missing endpoint changes the reported peak.

The same loop updates `max1=max(max1,xi1)` and `max2=max(max2,xi2)`, then reports `abs(max1)` and `abs(max2)`. This computes the magnitude of the largest signed (positive) sample, not the maximum absolute response over the full time history. If the intended metric is peak displacement magnitude, a larger negative excursion can be missed. If the intended metric is the largest positive excursion, the existing operation is consistent but should be labelled accordingly.

**Disposition:** medium-priority post-processing clarification. Confirm whether the reported response is a positive peak or an absolute peak, then define the time grid to include the requested final time if 30 s is the intended horizon. No time history was executed, no peak value was recomputed, and no reviewed or original notebook was modified.
