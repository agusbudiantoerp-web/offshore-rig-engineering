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


## Expanded static audit — 2026-12-14

- Added isolated reviewed copies for davit lifting, two-vessel tandem lifting, and Malahy nonlinear pipelay 2-D/3-D.
- Davit copy: finite/positive section and weight inputs, array dimension consistency, positive clamp spacing, normalized non-negative lift shares, and optional capacity checks.
- Two-vessel copy: prevents zero/one load-share singularities, invalid rope inclination, and invalid load-COG geometry before eye-spacing and rope-tension calculations.
- Malahy 2-D/3-D copies: explicit solver completion/failure status, exact final time interval for non-integral `t_end/h`, and mesh/pipe/support-domain preflight.
- Static pipelay profile adapter: kN output naming, input-domain checks, non-finite result rejection, and finite GA penalty contract. The inherited GA entry point is unchanged and does not yet call this helper.
- Latest CI evidence: **28 standard-library regression tests passed** on tested head `33461a8967b0aa402d28179c0c851f0232589458` ([workflow run](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49272427625)).
- The reviewed notebooks have not been executed. These are source/guardrail tests only; no numerical solver, finite-element result, load case, stress result, or offshore design has been independently validated.
- Original Ocean Intella source notebooks and solver modules remain unchanged. All reviewed copies and audit controls remain isolated on `audit/engineering-hardening`.


## Latest expanded suite — 2026-12-14

- Added A&R continuation step-cap tests, OTEC exact-time/final-interval tests, PDE static/dynamic completion guards, and syntax parsing of all reviewed notebook code cells.
- Latest CI: **32 regression tests passed** ([run 49273228643](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49273228643)).
- Latest reviewed-copy coverage includes fixed-leg, jack-up, monopod, davit, tandem two-vessel, Malahy nonlinear pipelay 2-D/3-D, A&R, OTEC, and PDE pipe.
- The PDE seabed-contact `f7` term and static/dynamic `g_eta` mismatch are explicitly unresolved; they were not modified.
- This suite verifies source invariants, notebook Python syntax, and preflight/control behavior. It does not execute notebooks, run numerical solver cases, verify physical equations, or establish design acceptance.


## Robotic S-lay audit extension — 2026-12-14

- Reviewed copies added for both `robotic_pipe_v8a_S_lay.ipynb` and `robotic_pipe_v8b_S_lay_with_stinger.ipynb`.
- Static equilibrium `fsolve` results and dynamic `solve_ivp` runs now require success, finite state and complete final-time coverage in the reviewed copies.
- Post-processing now uses actual adaptive intervals `np.diff(t_)` for velocity-difference acceleration reconstruction instead of a single estimated scalar time step.
- Stinger continuation helper checks each intermediate static solve.
- Latest CI run: **33 regression tests passed**, including AST parsing of reviewed notebook code cells ([run 49273858797](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49273858797)).
- No robotic S-lay notebook was executed; dynamic response, hydrodynamic assumptions, stinger contact, mesh/time-step convergence and engineering outputs remain unvalidated.


## Single-vessel tandem-lift audit extension — 2026-12-14

- Reviewed copy added for `tandem_lift_loss_of_load.ipynb`.
- Coupled and post-release integrations now require success, finite states and complete requested time coverage; integration tolerances are validated.
- Radiation least-squares fits require successful finite convergence. The prior min/max ratio passivity indicator is replaced with an explicit sampled-frequency non-negativity screen; this is not a continuous-frequency passivity proof.
- Latest CI evidence for the test commit: **34 regression tests passed** ([run 49274147987](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49274147987)).
- The notebook remains unexecuted. Vessel hydrodynamic coefficients, state-space fit quality, passivity between sampled frequencies, release load path, and stability conclusions require independent engineering review.


## Repository notebook coverage checkpoint — 2026-12-14

- Static source inventory identified **13 inherited offshore-engineering notebooks**. Each now has a separate reviewed copy under `engineering_validation/reviewed_notebooks/`; no inherited notebook was overwritten.
- Both tandem-lift variants now have solver-completion/finiteness checks and sampled-frequency radiation passivity screening; the two-vessel variant also retains load-share/rope/COG preflight.
- Latest regression evidence: **34 tests passed** ([run 49274388838](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49274388838)). The later documentation-only update has its own CI run pending/completed separately.
- This checkpoint closes the first-pass static inventory of notebooks and solver entry points. It does not close physical derivation, benchmark, convergence, model-form, class or design validation gates.


## Static pipelay GA unit audit extension — 2026-12-14

- Confirmed force-unit mismatch: inherited static solver returns kN (`N/1000`) while its variable name and GA reporting claim tonne-force. The separate chat/tool implementation performs the missing kN-to-tonnef conversion.
- Reviewed GA copy uses the validated static adapter and explicit tonne-force conversion. It rejects non-finite results and invalid stress ratios, applies an infeasibility penalty, and refuses to report a best candidate when no feasible candidate exists.
- Added regression tests for the unit contract, finite-fitness handling, and reviewed GA source syntax. No GA optimization run or notebook execution was performed.

## Second-pass equation-level review — 2026-12-14

- Added `engineering_validation/SECOND_PASS_EQUATION_REVIEW.md` documenting unit traces and unresolved equation-level checks for static pipelay, monopod and PDE pipelay.
- Static pipelay: dimensional path is internally traceable from annular areas through line weights and reported stress units. Roller-friction recurrence, sign convention, touchdown catenary/radius, pressure loading and combined stress criterion still lack independent derivation/benchmark. No formula was rewritten.
- Monopod: current eigenpairs are for a matrix assembled with soil stiffness frozen at 1.24 rad/s. The frequency-dependent eigenproblem is not solved self-consistently. No new eigen-solver was introduced without the underlying impedance derivation and coordinate definitions.
- PDE pipelay: seabed contact `f7` is computed but excluded from both residuals; static vessel restoring `g_eta` is excluded while the dynamic equation includes it. These are confirmed code-path facts, but intended physical treatment remains unresolved; no force-balance term was toggled.
- No notebooks, GA optimization or application were executed. These remain static-review findings, not engineering validation.

## Fixed-leg wave-dispersion solver hardening — 2026-12-14

- Confirmed the reviewed fixed-leg notebook used `fsolve(wavelength, 100)` twice and ignored convergence status and equation residual.
- Replaced that reviewed-copy calculation with a bracketed Brent root for the equivalent linear dispersion relation `ω² = g k tanh(k d)`; the physical equation and inputs are unchanged.
- Added finite/positive input validation, a root residual check, and regression tests for finite depth, deep-water limiting behavior, and invalid inputs.
- Original notebook unchanged; reviewed notebook not executed. This verifies the numerical helper in automated tests only, not the offshore platform model or wave-load design.

### Fixed-leg wave input consistency diagnostic (2026-12-14)

- The reviewed fixed-leg notebook now compares the supplied rounded wave number and angular frequency with values derived from the period/depth linear dispersion relation.
- For the notebook inputs (T=15.4 s, d=61 m, g=9.81 m/s²), derived values are k≈0.02014643658 rad/m and ω≈0.40799904592 rad/s; supplied values are 0.0201 rad/m and 0.408 rad/s.
- The difference is within the diagnostic's default 0.5% rounding tolerance. The check reports consistency and does not overwrite supplied values.
- CI: [54 regression tests passed](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49281814116). This includes static notebook syntax validation; no notebook was executed.

### Static pipelay roller recurrence — zero-friction limit benchmark (2026-12-14)

- Added an independent Gauss–Legendre quadrature hand-check for the frictionless circular-arc equilibrium integral (dT/d\phi=-Rw\sin\phi).
- Regression tests extract the nested legacy `T2` function from the unchanged solver and compare its `mu=0` limit against the independent integral for multiple arc-angle intervals.
- This is a bounded limiting-case check only. It does not validate finite-friction sign, the recurrence denominator, roller normal reaction, or local air/submerged line-load selection.
- Latest code/test CI: [56 regression tests passed](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49284628512). No notebook or application was run.


## Monopod frequency-sensitivity diagnostic — 2026-12-14

- Quantified inherited soil-fit factors at the two displayed frequencies: sliding changes from 0.960568 to 0.913186 (-4.9327%); rocking changes from 0.830120 to 0.625990 (-24.5904%) between 1.24 and 2.73 rad/s.
- Added a non-invasive helper, reviewed-notebook diagnostic cell, and regression tests. No stiffness matrix, eigenvalue, mode shape, or engineering result is modified.
- This quantifies sensitivity only; the intended fixed-frequency approximation and physical impedance formulation remain unresolved pending source derivation.


### PDE seabed penalty algebra-only regression — 2026-12-14

- Added an isolated scalar helper reproducing the inherited piecewise penalty magnitude, with no changes to notebook force assembly.
- The two branches meet at `k=d0/20` with common value `0.25 |fe_g|` and common slope `10 |fe_g|/d0`; tests cover C1 continuity, monotonicity, non-negativity and invalid inputs.
- This does not resolve seabed axis/sign, penalty calibration, contact activation, or the omitted `f7` residual term. No notebook or application was executed.


### Monopod independent characteristic-polynomial check — 2026-12-14

- Added `engineering_validation/monopod_eigen_audit.py` and regression tests that independently solve the scalar quadratic `det(K - lambda M)=0` and check characteristic residuals.
- The inherited matrix gives `lambda≈1.53758996` and `7.45669121 s⁻²`, i.e. `omega≈1.2400` and `2.7307 rad/s`, consistent with the notebook's displayed values.
- Off-diagonal terms remain mismatched by approximately `0.5962%`. This is not silently symmetrized; coordinate/energy derivation remains open.
- PDE vessel reference vectors are interpreted in two stages: initial catenary geometry and its zero lateral/yaw/roll plus `theta0` profile define the static reference; the solved static equilibrium `root_.x` defines the dynamic perturbation reference. The dynamic `eta` subtraction is therefore an equilibrium-relative increment, not by itself a demonstrated bug. The static vessel `g_eta` is computed but commented out of the static force vector, so its reference expression does not enter the active static residual.


### PDE staged reference / initial acceleration — 2026-12-14

- Static initial geometry is the catenary profile; the converged static state `root_.x` is then reused as the dynamic initial state with zero velocities.
- Dynamic vessel `eta` is measured from `root_.x`, so it is zero at the initial dynamic instant. With `t=0`, zero velocity, zero environmental force, and seabed reaction omitted from both residuals, the dynamic acceleration RHS is algebraically the negative of the static residual under the same force transformations.
- Clarified this conditional identity in the reviewed notebook and source-level regression test. It is not numerical validation and does not close the seabed-contact or residual-tolerance issues.


### Monopod matrix provenance cross-check — 2026-12-14

- Extended `monopod_eigen_audit.py` with reconstruction of inherited `M` and `K` from primitive notebook inputs and added regression coverage for all matrix entries.
- This checks parameter-to-matrix transcription plus the characteristic equation; it does not endorse the soil-fit equations, mass idealization, generalized coordinates, or non-symmetric cross terms.


### PDE contact traction direction and quadrature flags — 2026-12-14

- With notebook gravity `fe_g = -mp*g*e3`, the global `e3` axis is upward. For positive penetration, inherited `sigma()` returns `-k0*e3` (downward). This may be pipe-on-seabed traction rather than seabed reaction on pipe; body/action-reaction convention is unresolved, and the term remains omitted from active residuals. Do not flip or activate it without the weak-form derivation.
- Nonlinear internal-force terms `fun2_1`/`fun2_2` use one-point Gauss quadrature while several other terms use two points. Accuracy is not established; quadrature-order convergence is required. No order changed.


### PDE rigid-body kinematic identity checks — 2026-12-14

- Added `tests/test_pde_kinematic_identities.py` to extract and test only the reviewed notebook's `Ret_e_t`, `Πe`, and `dΠ` helper definitions.
- Regression checks verify proper-rotation orthogonality/determinant and compare `dΠ` with the centered finite-difference directional derivative of `Πe`. These checks are algebraic consistency checks, not independent validation of the Euler convention or governing structural model.
- No notebook execution, static/dynamic solver run, or engineering-formula change was made.


### PDE vessel Coriolis operator audit — 2026-12-14

- Confirmed the active vessel dynamic equation calls the inherited coriolis_matrix helper for both rigid-body and added-mass terms. Its sparse 6×6 operator is not skew-symmetric; a representative velocity vector produces nonzero nu.T @ C(nu) @ nu (about 1.415e8 in the inherited coefficient units).
- This conflicts with the zero-power property of a conventional energy-preserving Coriolis/centripetal representation. It is a high-priority model-form concern, not an automatic formula correction: the notebook's Fossen rig.m reference, velocity/frame convention, and any intended reduced approximation must be checked before changing it.
- Added tests/test_pde_vessel_matrix_audit.py to check the inherited mass/damping/restoring matrix symmetry and definiteness properties and to lock the observed Coriolis skew-symmetry/power finding. The tests execute only extracted coefficient definitions/helper, not notebook solvers.
- No engineering equation or result changed; no notebook, static/dynamic solve, GA optimization, or manual application test was performed.


### PDE bending-strain response metric — 2026-12-14

- The reviewed dynamic post-processing previously selected the largest signed transverse moment component. This can return a negative bending strain or understate the resultant when both orthogonal bending components contribute.
- Added `engineering_validation/pde_bending.py` and changed only the isolated reviewed notebook's reported sagbend strain to use the Euclidean resultant of the two transverse bending moments. Static/dynamic equations and solver trajectory are untouched.
- Tests cover sign-invariant resultant magnitude and invalid inputs. Confirm the torsion/bending component mapping against the source formulation before design use; no notebook was executed.


### PDE vessel matrix algebraic screening — 2026-12-14

- Extracted the inherited 6-DOF `MRB`, `MA`, `D`, and `G` arrays directly from the reviewed notebook source (no notebook execution).
- `MRB`, `MA`, `M=MRB+MA`, and `D` are symmetric positive definite for the literal coefficients. `G` is symmetric positive-semidefinite with three numerical zero eigenvalues.
- Added `engineering_validation/vessel_matrix_diagnostic.py` and regression tests that re-extract notebook literals. No engineering coefficients or solver equations were changed. Confirm physical DOF/reference-point meaning and hydrostatic restoring derivation before design use.


### PDE distributed pipe inertia assembly — open, potentially material

- `fun1` integrates `N1*N2=(1-x²)/4` for translational inertia and the result is placed into one independent 6×6 block per node; no inter-node mass blocks are assembled in the current acceleration solve.
- A conventional two-node consistent mass formulation requires `N1²`, `N2²` diagonal terms and `N1*N2` off-diagonal coupling, yielding the scalar `h/6 [[2,1],[1,2]]` coefficient matrix before line-mass/orientation factors.
- Intent may be a deliberate lumped/reduced formulation, so this remains unresolved pending weak-form and interpolation derivation. No mass or solver equation was modified. Require total-mass and rigid-body-mode benchmarks before design use.


### PDE pipe two-node inertia coefficient comparison — 2026-12-14

- Exact `N1*N2` integration gives `h/6`. A conventional linear consistent mass element has diagonal `h/3` and inter-node `h/6`; the inherited `fun1` contributes only diagonal `h/6` per node, i.e. half the conventional element diagonal and no inter-node coupling for an isolated element.
- Added `engineering_validation/pde_mass_assembly_audit.py` and source-level tests. This quantifies deviation from conventional consistent mass, but does not determine whether a reduced/lumped formulation was intended. No engineering equation changed pending weak-form derivation.


### PDE internal-force quadrature clarification — 2026-12-14

- The `fun2_1`/`fun2_2` integrands are affine in natural coordinate `xi` because only the explicit `(1±xi)` factor varies; `ne` and `me` are evaluated independently of `xi`. One-point Gauss-Legendre is exact for this implemented affine integrand.
- Downgrade the specific one-point quadrature concern for these internal-force terms. Midpoint strain/curvature modeling and other nonlinear quadrature terms remain separate review items. No code changed.


### PDE vessel Euler kinematics audit — 2026-12-14

- Verified by independent finite differences that the notebook's `Πe qdot` is spatial angular velocity for `R=Ry(theta)Rx(phi)Rz(psi)`; `R.T @ Πe qdot` is the corresponding body angular velocity used in `body_frame_nu` and the vessel Jacobian.
- The notebook's `dΠ` matches the analytic directional derivative of `Πe`. Rotation matrix is orthogonal with determinant +1 for representative nonsingular and general angle samples.
- Added `engineering_validation/pde_vessel_kinematics.py` and regression tests. This supports internal algebraic consistency, not external frame/reference-point provenance. No solver equations changed.


## PDE vessel generalized mass mapping — 2026-12-15

- Independently derived the generalized velocity Jacobian used by the reviewed notebook: `J = block_diag(R.T, R.T @ Πe)`. Under the notebook's `R = Ry(theta) @ Rx(phi) @ Rz(psi)` convention, `det(J)=cos(phi)`; the Euler-coordinate map is singular at `phi=±π/2` modulo π.
- Verified the congruence transform `M_q=J.T @ M_body @ J` preserves kinetic energy exactly at the algebraic level: `qdot.T @ M_q @ qdot = (J @ qdot).T @ M_body @ (J @ qdot)`. For symmetric positive-definite body mass and nonsingular J, the generalized mass remains symmetric positive-definite.
- Added isolated diagnostic helper `engineering_validation/pde_vessel_generalized_mass.py`, regression tests in `tests/test_pde_vessel_generalized_mass.py`, and derivation note `engineering_validation/PDE_VESSEL_GENERALIZED_MASS_AUDIT.md`.
- The helper is not wired into the inherited solver. No Euler threshold, coordinate representation, solver equation, or engineering result was changed. Whether actual operating roll angles approach the singularity remains unverified because notebooks are not being executed at this stage.
- This closes an algebraic identity check only; coefficient provenance, reference frame, physical model validity, and design validation remain open.


## PDE vessel Coriolis energy-identity audit — 2026-12-15

- Re-derived the power identity for the inherited operator C(M,nu)=M (||nu|| L): for symmetric M, energy neutrality for all velocities requires M L + L.T M = 0.
- The reviewed notebook's sparse L does not satisfy ordinary skew-symmetry, and the source-extracted regression test records nonzero quadratic power for a representative vessel velocity. The same generic helper is assigned to both rigid-body and added-mass Coriolis terms.
- This is a confirmed energy-identity violation for the tested inherited operator/state and a high-priority model-form concern. It is not yet safe to replace: recover the exact cited Fossen MSS rig.m implementation, velocity ordering, body frame/reference origin, and rigid-body/added-mass momentum conventions first.
- Do not merely antisymmetrize the sparse operator or substitute a generic textbook matrix. No solver or notebook equation changed; no engineering response was recomputed.
- Latest prior CI for commit 9f08edd891ade4b6f47d5c34b3e3514862929f8f completed successfully: 104 tests passed. The new documentation-only Coriolis derivation and register update require their own branch-head CI confirmation.


## PDE vessel Coriolis — source-backed correction in reviewed notebook (2026-12-15)

- Recovered the official Cybergalactic MSS source `LIBRARY/modeling/m2c.m` (blob `ecee098a37e5d0365fc30baa9be150b804c1b015`). Its documented 6-DOF ordering is `[u,v,w,p,q,r]` and its examples explicitly compute rigid-body and added-mass terms separately using `m2c(MRB,nu)` and `m2c(MA,nu)`.
- The reviewed notebook's former sparse norm-scaled Coriolis helper was replaced by a direct Python transcription of the MSS momentum-partition/cross-product construction. The original notebook and inherited source remain unchanged.
- Regression tests independently transcribe MSS `m2c`, compare both MRB and MA contributions, verify skew-symmetry and zero quadratic power, reject invalid inputs, and guard the reviewed notebook against the old sparse operator.
- This correction changes the Coriolis force and can change vessel response when the reviewed notebook is eventually executed. It is isolated to the reviewed copy and has not been numerically run. Confirm the exact coefficient-source revision, body-frame velocity order and reference point before design use.
- CI for the new source-backed correction is pending; do not reuse the earlier 104-test result as validation of this change.


## PDE seabed penalty law — 2026-12-15

- Added an isolated helper reproducing the notebook's piecewise scalar penalty law and tests for C1 continuity at the branch join, nonnegative monotone magnitude, and invalid input rejection.
- At the transition (k=d0/20), both branches give (k0=0.25\|f_e\|); both first derivatives equal (10\|f_e\|/d0). This verifies algebraic smoothness of the scalar law, not physical calibration.
- Confirmed source-level residual omission: f7 is computed only at the lower boundary node and is commented out of both static and dynamic residual assembly. It therefore currently contributes no seabed reaction to either solve.
- No contact term was enabled. The weak-form sign, contact boundary condition, datum/elevation and intended nodal/distributed treatment remain unresolved.


## PDE static equilibrium residual acceptance — 2026-12-15

- Confirmed the reviewed notebook checks LM `root.success` and finite values, then prints the residual norm, but does not enforce a residual acceptance criterion. LM success can represent least-squares termination without a zero residual.
- Raw residual norm mixes translational force and rotational moment units; no arbitrary tolerance was introduced.
- Added isolated metrics helper and tests. Without caller-supplied characteristic scales and an explicit tolerance, its status remains REVIEW_REQUIRED. No solver settings or equations changed.


## Quacking Dolphin application hardening — 2026-12-15

- Corrected the Streamlit chat lifecycle: agent invocation is gated by a submitted prompt, only user/assistant messages are rendered, conversation history is passed explicitly, and the previous process-global checkpointer/shared thread identifier is removed.
- Added secure API-key loading from local ignored config, environment variables or Streamlit Secrets; added runtime dependencies, a non-secret secrets example, and deployment instructions.
- Updated the live tool input schema to finite floats so fractional dimensions/material properties are preserved. The shared static-pipelay input preflight now runs before the first inherited solver equation.
- The numerical equations and stress calculations remain unchanged. The preflight only rejects invalid/non-finite/out-of-domain input sets; it does not validate the underlying model.
- Latest completed branch-head CI at commit `224ac95006af9710af50b52441aee9f1617ef5dc`: **128 tests passed** ([run 49399624021](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49399624021)). Subsequent documentation update is awaiting its branch-head run.
- No Streamlit app, LLM agent, notebook, GA optimizer or engineering solver has been launched/executed. Manual application testing is not yet authorized by the validation status.


## Static pipelay roller-contact literature cross-check — 2026-12-15

- Located two directly relevant S-lay roller-contact studies: Zan et al. (2018), DOI 10.3390/pr6120261, and Liang et al. (2018), DOI 10.1016/j.apor.2017.12.007.
- The studies describe discrete pipe/roller contact, contact-state checks and roller reaction-force treatment. They use contact formulations different from the inherited static friction recurrence.
- These references reinforce that roller reaction/contact assumptions require explicit derivation, but do not prove the inherited recurrence wrong or verify its finite-friction denominator/sign.
- The independent `mu=0` quadrature benchmark remains a limited frictionless check. The finite-friction recurrence remains NOT VERIFIED pending its own free-body derivation and independent benchmark. No formula changed.


## Static pipelay touchdown catenary identity — 2026-12-15

- Independently derived the flexible-catenary relationship under uniform positive submerged line weight and horizontal touchdown tangent: `a=H/w`, `T=H sec(theta)`, and `dz=a(sec(theta)-1)`.
- This implies the inherited identities `T(1-cos(theta))=w dz`, `H=T-w dz=T cos(theta)`, and `R_TD=H/w`. Added an independent parameterization helper and tests comparing it to the live tool's unchanged lay-off expressions.
- This closes an algebraic subproblem under stated assumptions only. Datum, angle convention, suspended-pipe boundary conditions and suitability of the flexible-catenary approximation remain open. Helper is diagnostic only; no solver formula or result changed.


## Monopod frequency-dependent eigenfrequency — conditional diagnostic — 2026-12-15

- Solved the literal matrix characteristic equation `det(K(omega)-omega²M)=0` with the notebook's empirical soil-fit functions evaluated at the unknown frequency, restricted to their common positive domain.
- Conditional roots: approximately 1.239996 and 2.591554 rad/s. The inherited frozen-coefficient second mode is approximately 2.7307 rad/s (about 5.10% higher).
- Added an isolated normalized-residual/root-finding helper and regression tests. This does not prove that the empirical coefficients are intended as unknown-frequency functions or validate the matrix/coordinate physics. It is not wired into the notebook; inherited modal outputs remain unchanged.


## PDE seabed penalty vector direction — source-coordinate reconciliation — 2026-12-15

- Compared the reviewed notebook with Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, Section 2.6 and Fig. 1. The source uses a downward `e3) axis and defines `k=u·e3+d0/2), `r_e=k_s(k)e3).
- The notebook uses positive z upward, so `e3_source=-e3_notebook). Its `k=-z+d0/2) and `sigma=-k0 e3_notebook) are coordinate-equivalent to the source penetration and resistance vector. The earlier apparent vector-direction mismatch is therefore **not a demonstrated sign defect**.
- The dynamic residual's outer negative sign is consistent with the source's subtraction of `r_e), provided the remaining weak-form mapping is correct. The confirmed issue remains that `f7) is excluded from both static and dynamic residual assembly. No sign was flipped and no contact term was activated.


## PDE seabed interaction source mapping — 2026-12-15

- Recovered the governing reference used for the model form: Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009. Eq. (31), Eq. (38), and energy Eqs. (70)/(74) define the seabed resistance, piecewise spring law and corresponding contact potential.
- The notebook's scalar penalty coefficients match the source structure. The vertical coordinate is reversed relative to the paper's figure; after `e3_source=-e3_notebook), the notebook's penetration and resistance vector are coordinate-equivalent. No sign correction is warranted from the apparent vector direction alone.
- The notebook still computes `f7` only at the lower boundary and excludes it from static and dynamic residual sums. The contact potential is therefore absent from the implemented discrete force/energy path. This is a model-form gap relative to the cited full contact model if that is the intended model; the correct discrete weak-form contribution and contact domain remain to be derived. No force term was activated.


## PDE vessel static restoring boundary — source comparison — 2026-12-15

- Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, includes vessel hydrostatic restoring in its low-speed equation of motion (Eq. 41) and derives heave/roll/pitch restoring components in Section 2.7.2 (Eqs. 57–63).
- The reviewed notebook computes `g_eta=T.G@eta` in the static vessel boundary but comments it out of `F_body`; the dynamic boundary includes incremental `g_eta`.
- This is a confirmed source-code difference and a potential static model-form omission if the static vessel pose is free. It may be intentional if the static stage prescribes/fixes the vessel pose. The upper-boundary static constraint and restoring reference must be established before changing the residual. No term was enabled.


## PDE seabed contact potential identity — 2026-12-15

- Added the source-model contact potential `U(k)=∫_0^k k_s(x)dx` to the isolated diagnostic helper and verified numerically that `dU/dk=k_s(k)` in both branches and at the C1 transition.
- Added monotonicity, nonnegativity and invalid-input tests. This validates the scalar spring's conservative potential, not the notebook's residual assembly; `f7` remains excluded and no contact term is wired into the solver.


## Static pipelay touchdown stress interaction — 2026-12-15

- Independently verified the live tool's zero-shear equivalent stress interaction `sqrt(σ_axial²+σ_hoop²-σ_axialσ_hoop)` as the plane-stress von Mises invariant and confirmed that both bending extreme fibres are evaluated.
- Added a helper with the full `+3τ²` term and regression tests for the zero-shear limit, bending envelope and non-finite inputs.
- This does not validate omitted shear, external-pressure stress assumptions, coating/load transfer, ovalization, residual stress or design allowables. Diagnostic is not wired into the solver; no stress result changed.


## PDE lower-end dynamic clamp and model-scope disposition — 2026-12-15

- Governing source Jensen et al. (2010), Eq. 39, prescribes a clamped seabed endpoint. Static residual already fixes all six lower-node coordinates, but the inherited dynamic ODE did not explicitly constrain node 0's twelve first-order state derivatives.
- Added a boundary helper and wired it into the reviewed notebook dynamic RHS to zero all six coordinate and six velocity derivatives at node 0. Regression tests cover indexing, non-mutation, preservation of other nodes and input validation. Notebook remains unexecuted.
- This does not add distributed seabed contact. Source Eqs. 31/38 describe a spring acting on pipe sections in contact; notebook interior-node contact remains absent. Acceptable only if the modeled domain is the suspended span with a fixed touchdown endpoint; a finite laid/contacting span requires distributed weak-form contact.
- The static pipe solve uses a prescribed upper-boundary surge wrench and omits vessel restoring. It is not a coupled static vessel-plus-pipe hydrostatic equilibrium. Dynamic restoring is incremental about the solved static pipe reference. Report scope must reflect this distinction.



## PDE hydrodynamic drag frame correction — source-backed reviewed-copy change — 2026-12-15

- Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, Eqs. (34)–(36), defines relative velocity by subtracting spatial current and transforming the result into the pipe material frame before applying axial/transverse Morison drag.
- The reviewed PDE notebook now calls the independent frame-consistent helper from both element drag assemblers. It maps the resulting local drag back to the spatial frame once; the former duplicate rotation is removed.
- The inherited drag coefficients, pipe diameter, water density, combined transverse-speed law, and residual force sign are retained. The original notebook is unchanged.
- The change assumes the three inherited current components are expressed in the spatial frame. Confirm their upstream provenance before nonzero-current production use. No notebook execution or solver simulation was performed.
- Regression tests cover aligned and rotated-pipe axial drag, combined transverse drag, rotation covariance, input/overflow rejection, and reviewed-notebook wiring. Latest full CI count is not yet established for this new head.
- Separate blockers remain: pipe mass/added-mass partition, seabed contact omission/domain, static vessel restoring scope, equilibrium residual acceptance, and remaining model-specific validation.


## PDE seabed-contact weak-form omission — source-backed finding — 2026-12-15

- Jensen et al. (2010), DOI 10.1016/j.oceaneng.2009.12.009, Eqs. (38), (96) and (97), places the seabed spring force in the distributed Galerkin spatial integral over the pipe domain.
- In the reviewed notebook, `fun7_1`/`fun7_2` exist, but only `fun7_2` is evaluated at node 0; interior entries are zero. Both static and dynamic residuals comment out the `+ f7` contribution. Contact is therefore excluded from both assembled residuals.
- This is a confirmed implementation difference from the source weak form. Its engineering significance depends on whether the modeled configuration includes a finite contact interval. The source/domain/contact interpolation/sign/reference state must be resolved before any contact term is enabled.
- Added `tests/test_pde_seabed_contact_assembly_source.py` to guard the current finding. It deliberately does not assert that exclusion is acceptable or alter solver behavior. No notebook execution or simulation was performed.


## PDE inherited rotary inertia comparison — 2026-12-15

- Added `compare_inherited_rotary_inertia()` to compare notebook `I1`/`I2` annular formulas against layer-resolved concentric material moments.
- The formula structure is consistent with a homogeneous annular mass distribution, but inherited `mp` provenance remains unresolved. Coating, contents, and marine growth change radial mass distribution and therefore section rotary moments.
- Added tests for bare-pipe comparison, multilayer moments, and invalid inputs. Diagnostic-only; no solver equations or notebook outputs changed.


## PDE rotary mass-property diagnostic — CI checkpoint — 2026-12-15

- Added layer-resolved comparison for the inherited `I1/I2` annular rotary-moment expressions, plus source guards for the inherited `mp`, gravity, and inertia assignments.
- The first CI attempt found a syntax error caused by escaped newline characters in the geometry output mapping; corrected in commit `cc0c803849d2af1c62467fe43a54f285738a53fe`.
- Final CI run [49424647474](https://github.com/agusbudiantoerp-web/offshore-rig-engineering/actions/runs/49424647474) passed **231 tests**. The reviewed notebook remains unexecuted and the diagnostic remains disconnected from the solver.
- The actual certified pipe/material schedule, contents state, layer distribution, and added-mass coefficient provenance are still required. Application remains **NOT READY** for manual testing.

## PDE mass parameter role mismatch — 2026-12-15

- Jensen et al. (2010), Eq. (28), uses physical pipe mass per unit length in translational inertia. Eq. (33) separately accounts for buoyancy using (m_P - rho_w A)g.
- Reviewed notebook reuses mp=125.90 kg/m (commented as submerged pipe weight) in both translational inertia and gravity. With OD 0.762 m, ID 0.696 m, steel density 7850 kg/m3 and declared water density 1025 kg/m3, independent values are: steel mass 593.2818 kg/m, displaced water 467.4376 kg/m, net submerged mass 125.8441 kg/m. The inherited value is within 0.0445% of net submerged mass, but structural mass is about 4.71 times larger.
- This is a strong source-backed indication that net submerged mass is reused as inertial mass. No solver change made; confirm certified material schedule and intended parameter semantics first. Added source and quantitative regression guards.
- The source paper explicitly neglects pipe added mass for its low-velocity pipelay formulation (Sec. 2.5.2, Eqs. 34–36). Treat that as a stated model assumption, not automatically a coding defect; application-specific adequacy remains open.
