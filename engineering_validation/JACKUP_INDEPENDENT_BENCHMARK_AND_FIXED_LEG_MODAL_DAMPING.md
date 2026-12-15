# Independent Jack-up Spectral Benchmark and Fixed-Leg Modal Damping Review

**Date:** 2026-12-15  
**Branch:** `audit/engineering-hardening`  
**Status:** independent reference implementation added; not yet executed in GitHub Actions at time of writing; no inherited solver or notebook is wired to it.

## 1. Jack-up: independent derivation

Use a single consistent FPS basis: length ft, time s, force lb, mass slug, density slug/ft³, and angular frequency rad/s. The reviewed notebook supplies water weight density `rho_g=64.3 lb/ft³`; convert to mass density as `rho=rho_g/g` before using Morison's inertia term.

For linear Airy waves, with wave amplitude `a`, water depth `h`, vertical coordinate `z∈[-h,0]`, and wave number `k`:

```
u(z,t) = a*omega*cosh(k*(z+h))/sinh(k*h) * cos(omega*t)
|du/dt| = a*omega^2*cosh(k*(z+h))/sinh(k*h)
```

For a fixed vertical circular cylinder, the Morison inertia force per unit vertical length is

```
f_I(z,omega) = rho*CM*(pi*D^2/4)*|du/dt|
```

Integrating over the full still-water column uses

```
integral[-h,0] cosh(k*(z+h))/sinh(k*h) dz = 1/k
```

Therefore the force/elevation transfer for N identical, coherent legs is

```
H_F_eta(omega) = N*rho*CM*(pi*D^2/4)*omega^2/k
```

This has units lb/ft per ft of wave elevation, i.e. lb/ft. The equal-leg coherence multiplier is an explicit simplifying assumption, not a demonstrated jack-up load-sharing model. The current independent code defaults to one leg; change `leg_count` only when the load-sharing assumption is supported.

For the inherited linear SDOF parameters:

```
H_xF(omega) = 1 / (k1 - m*omega^2 + i*c1*omega)
H_xeta(omega) = H_xF(omega)*H_F_eta(omega)
S_x(omega) = |H_xeta(omega)|^2 * S_eta(omega)
sigma_x^2 = integral S_x(omega) d(omega)
```

The independent benchmark integrates the response spectrum numerically and reports `sigma_x` and `3 sigma_x`. It also reproduces the inherited integral as a separate diagnostic, so dimensional disagreement remains visible rather than being hidden by a replacement.

## 2. Comparison with inherited formulation

The reviewed notebook uses

```
G_omega2 = (3*pi/8*(rho_g/g)*D^2*CM)^2
variance_inherited = integral 2*G_omega2*S_eta /
                     ((k1-m*omega^2)^2 + c1^2*omega^2) d(omega)
```

The independent transfer requires the frequency-dependent factor `omega^2/k(omega)` and the full circular area `pi*D^2/4`. The inherited `G_omega2` is not the Morison force/elevation transfer derived above. In the FPS basis, the inherited integral's output dimensions reduce to s⁴, so its square root is s², not ft. It must not be interpreted as a displacement.

The factor 2 in the inherited integral is retained for parity diagnosis only. Whether a factor 2 belongs depends on the precise one-sided/two-sided spectral convention in the cited reference; it must be confirmed from the source convention rather than silently removed or retained as validated.

## 3. Wave-number limitation

The reviewed jack-up notebook does not declare water depth or wave number. The benchmark currently uses the explicitly labelled deep-water relation `k=omega^2/g` as a reference baseline. This is not a project-condition result. Before project comparison, supply the design water depth and solve

```
omega^2 = g*k*tanh(k*h)
```

at every frequency. A finite-depth wave-number curve must then be used in the same Morison integral. The significant-height parameter `B=3.11/Hs_m^2` is retained with the notebook's metre-based empirical convention; the coefficient must not be reused after converting Hs to feet.

## 4. Benchmark implementation and gates

Added:
- `engineering_validation/benchmarks/jackup_independent_spectral_benchmark.py`
- `tests/test_jackup_independent_spectral_benchmark.py`

The implementation imports neither production solver nor notebook. Tests cover PM positivity, analytical full-depth Morison transfer, SDOF complex dynamic stiffness, spectral integration, invalid domains, and presence of both independent/inherited paths.

Not yet established:
- finite-depth project wave-number input;
- drag contribution and KC/Reynolds-dependent coefficients;
- hydrodynamic shielding/interference and phase coherence between legs;
- actual leg count, orientation, bracing, and load sharing;
- spectral band/grid convergence and comparison against the cited Wilson example;
- agreement with any validated time-domain or commercial hydrodynamic benchmark.

## 5. Fixed-leg: modal damping

The reviewed fixed-leg model declares `zeta1=zeta2=0.05` and uses damped modal convolution. For mass-normalized modes `Phi.T M Phi=I`, classical modal damping implies

```
C_modal = diag(2*zeta_i*omega_i)
C_physical = M*Phi*C_modal*Phi.T*M
Phi.T*C_physical*Phi = C_modal
```

An isolated helper now constructs this physical damping matrix only for a complete square, mutually mass-orthogonal modal basis, and checks its modal projection. This is a diagnostic construction of classical damping; it does not prove that the real platform damping is classical or that 5% is justified.

The reviewed notebook's equal 5% ratios therefore remain assumptions requiring source/design-basis evidence. A measured or specified physical damping matrix should be projected into modal coordinates and checked for off-diagonal coupling before using independent scalar modal convolution.

## 6. Fixed-leg: load projection and member-level load path

The correct linear modal force projection is `p_modal=Phi.T*F_physical`; reconstruction is `q_physical=Phi*q_modal`. The reviewed copy already uses the same physical load vector for both modes and reconstructs through the mode matrix.

However, the current notebook reduces hydrodynamic loads to two generalized components through depth integrals and a point-load term. This does not independently demonstrate the distribution of loads among individual legs, braces, and joints. Required next checks:
- retain member-wise Morison load vectors before structural assembly;
- document each member's local/global axis transformation and sign convention;
- assemble nodal/member loads and independently recover the two generalized forces;
- compare resultant force and overturning moment before and after projection;
- verify equilibrium and modal orthogonality residuals;
- check whether drag, inertia, buoyancy, current, and wave phase are all represented consistently.

## 7. Change control and status

No inherited notebook or production solver equation was changed. The reviewed notebooks remain unexecuted. The new benchmark and modal damping helpers are reference-only. Passing their unit tests will establish software/math consistency of these isolated helpers, not design adequacy, class compliance, or operational readiness.


## 8. Finite-depth jack-up extension — 2026-12-15

Added `finite_depth_wave_number`, solving `omega² = g*k*tanh(k*h)` by a bracketed bisection method, and `independent_jackup_finite_depth_benchmark`, which requires `water_depth_ft` explicitly. No default project depth is fabricated. The original jack-up reviewed notebook contains no water-depth parameter; its stated `l=265 ft` is leg height, not a substantiated water depth. The finite-depth benchmark therefore cannot yet be reported as a project-condition result until the user/design basis supplies water depth.

The existing deep-water calculation remains a separately labelled reference only. The finite-depth implementation reports dispersion residual and wave-number range so its root solution can be audited.

## 9. Fixed-leg member-wise load and equilibrium extension

Added `engineering_validation/benchmarks/fixed_leg_member_loads.py`. For a supplied straight member geometry, it:
- clips the member to the submerged interval;
- evaluates Airy horizontal velocity and acceleration at Gauss-Legendre points;
- projects velocity/acceleration perpendicular to the member axis;
- evaluates Morison drag and inertia line loads;
- integrates total member force and moment about a declared origin;
- returns linearly interpolated endpoint force contributions and checks force conservation on assembly.

The utility is SI-only and requires actual member endpoints, diameter, Cd, Cm, water depth, and wave parameters. It does not infer brace/leg geometry from the fixed-leg notebook's two lumped hydrodynamic load groups. The endpoint-force interpolation conserves resultant force, but does not supply consistent beam-end moments; those require the actual element shape functions and local stiffness formulation.

The fixed-leg reviewed notebook does provide a wave water depth `d=61 m`, period `T=15.4 s`, and member-group diameters/counts (`Dl=5.5 m, Nl=4, Dc=4.3 m, Nc=2`), but it does not provide complete 3D endpoints, brace connectivity, member orientation, or joint coordinates. Therefore the generic member benchmark is testable but cannot yet produce a credible per-member structural load distribution for this platform without its geometry/model export.

## 10. Remaining input gates

For jack-up finite-depth project results, provide design water depth (ft) and confirm whether it is measured to seabed at the leg location. Also confirm whether the 265 ft leg height includes above-water length and whether the SDOF mass/stiffness/damping are retained from the cited reference.

For fixed-leg member-level loading, provide a geometry/structural model export containing node coordinates, member connectivity, section diameters, and member type/orientation. Confirm whether the two diameters/counts in the notebook represent vertical legs/columns or another equivalent grouping, plus Cd/Cm and any marine growth/current assumptions.

No original notebook or production solver was changed.


## 11. Parametric fixed-leg jacket reference geometry

A geometry-only reference generator is available in
`engineering_validation/benchmarks/fixed_leg_reference_geometry.py`.
It creates a symmetric four-leg jacket with vertical leg segments, perimeter
horizontal members at each elevation, and X-bracing on each face and bay.
Coordinates use metres, with SWL at z=0 and seabed at z=-water_depth.

The defaults (61 m water depth, 30 m leg spacing, three bays, 1.8 m leg
diameter and 0.9 m brace diameter) are software demonstration assumptions.
They are not extracted from the reviewed notebook or any field project.
The generated model is explicitly tagged
`ILLUSTRATIVE_REFERENCE_ONLY`. Geometry validation checks unique IDs,
connectivity, positive dimensions, and elevation coverage; it is not a
structural adequacy check.

The generated member endpoints can be passed to the independent Morison
member-load utility. Before using results as design evidence, replace every
assumed dimension and coefficient with an approved project model, and add
actual support/foundation stiffness, hydrodynamic coefficients, marine growth,
current, shielding, and structural element formulation. Endpoint force
interpolation is not a substitute for consistent beam-element load vectors.


## 12. Integrated reference-case execution and application page

The four-leg jacket geometry is now connected to the independent member Morison
integrator through `engineering_validation/benchmarks/fixed_leg_reference_case.py`.
For a declared regular-wave phase, the case evaluates every leg, horizontal,
and diagonal member and returns a member table containing submerged length,
force components, moment components about the seabed origin, and force magnitude.
It also assembles the global hydrodynamic force and moment resultants and reports
the endpoint-force conservation residual.

The interactive Streamlit page is
`ocean_intella/quacking_dolphin/pages/1_Offshore_Structural_Benchmarks.py`.
It provides a 3D jacket member visualization, member-load table, CSV export,
global resultant summary, and jack-up finite-depth sensitivity over selectable
water-depth scenarios. Runtime requirements include SciPy for the spectral
integration and Plotly for the 3D geometry view.

The global moment is a hydrodynamic load resultant about the stated seabed
reference origin. It is not a support reaction, member-end moment, or proof of
static equilibrium. No stiffness model, foundation restraint, structural
response, stress, fatigue, or code check is solved here. The jack-up scenario
depths are user-selected sensitivity cases, not inferred operating conditions.


## 13. Wave screening and application smoke test — 2026-12-15

The fixed-leg reference case now reports the dimensionless quantities
`H/h`, `H/L`, and `kh`, together with wavelength. These are screening
indicators for reviewing relative wave height, steepness, and relative depth.
No universal threshold is encoded and no automatic pass/fail conclusion is
made about Airy linear-wave validity or wave breaking. The user must confirm
the selected wave theory against the applicable design basis.

The CI workflow now has two independent jobs:
- `unit-tests`: isolated engineering guardrail and benchmark unit tests;
- `streamlit-startup-smoke`: installs the application runtime requirements,
  starts the Streamlit entry point without requiring a Groq API key, and checks
  the local Streamlit health endpoint.

Both jobs passed for the startup-smoke workflow run on the audit branch. This
proves that the app entry point starts in the CI environment; it does not prove
that a deployed Streamlit Cloud instance is configured, nor does it replace
manual browser testing of the interactive benchmark page.

To run locally from the repository root:

```powershell
python -m pip install -r ocean_intella/quacking_dolphin/requirements.txt
python -m streamlit run ocean_intella/quacking_dolphin/app.py
```

Open the app's sidebar and select **Offshore Structural Benchmarks**. The
benchmark page itself does not require `GROQ_API_KEY`; the separate chat
agent requires that secret to answer chat requests. Use Python 3.11 for parity
with the CI environment. All displayed reference-case outputs remain
illustrative and are not project design results.


## 14. Independent fixed-leg load assembly audit — 2026-12-15

Added `engineering_validation/benchmarks/fixed_leg_load_assembly_audit.py`.
This audit independently sums the six force/moment components from the member
load table using `math.fsum`; it does not call the reference case's
`assemble_member_wrenches` routine. It compares each component with the
declared global resultant using explicit absolute and relative tolerances.

The audit also checks required fields, finite numeric values, positive member
diameters, nonnegative submerged lengths, per-row force-magnitude consistency,
duplicate IDs, and expected-vs-actual member IDs. The Streamlit fixed-leg page
now displays the audit status and component-by-component calculated value,
expected value, residual, and tolerance.

Unit tests cover the 52-member reference case, global resultant mismatch,
duplicate/missing IDs, corrupt force magnitude, and invalid tolerances.
A passing result verifies independent arithmetic closure of the exported
member resultant table only. It does not validate wave theory, hydrodynamic
coefficients, geometry against a real platform, member-end load vectors,
structural stiffness, support reactions, stresses, fatigue, or design code
compliance. The current linearly interpolated endpoint forces are still not
consistent beam-element loads.
