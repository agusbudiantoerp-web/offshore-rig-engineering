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
