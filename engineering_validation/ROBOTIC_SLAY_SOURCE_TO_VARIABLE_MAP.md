# Robotic S-lay v8a / v8b — source-to-variable map

**Branch:** `audit/engineering-hardening`  
**Purpose:** trace inherited notebook inputs and outputs before adapter integration.  
**Handling:** both original notebooks are immutable source assets. Adapters may alter input assignments and solver-control settings in an in-memory copy only; governing equation cells are not rewritten.

## 1. Source identity

| Variant | Repository path | Git blob SHA | Notebook cells | Default segment count |
|---|---|---|---:|---:|
| S-lay v8a | `ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb` | `ce43a824ab5096f4bef86be14f7b3ecdf6e76ec0` | 168 | 12 |
| S-lay v8b with stinger | `ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb` | `68cce5ff9f1707234804ee3b88e380c90ad69059` | 176 | 42 |

Cell references below are zero-based notebook cell indexes. Both notebooks cite Gullik Anthon Jensen's offshore pipelay dynamics work in their markdown.

## 2. Shared input map

| Variable | v8a/v8b default | Meaning | Unit / mapping status | Cell |
|---|---:|---|---|---:|
| `N` | 12 / 42 | Number of pipe links / generalized angle DOFs | count; mesh parameter | 8 |
| `pipe_weight_per_unit_length` | 179.7 | Submerged pipe mass per unit length, as labelled | kg/m; later combined with displaced-water mass to form dry mass | 9 |
| `h` | 34 | Water depth / target catenary vertical coordinate | m | 10 |
| `Fx_0` | 1,515,000 | Initial horizontal vessel force / catenary horizontal tension | N | 12 |
| `mn` | 39,989,000 | Vessel mass | kg | 21 |
| `L` | 169 | Vessel hull length | m | 22 |
| `Xg` | 78 | Vessel x-centre-of-gravity coordinate | m; reference origin not fully documented | 22 |
| `Cd` | 0.87, last 1.6 | Per-link drag coefficient | dimensionless | 28 |
| `qw` | 1025 | Water density | kg/m³ | 29 |
| `d0` | 0.508 | Pipe outside diameter | m | 29 |
| `dI` | 0.442 | Pipe inside diameter (508 mm OD, 33 mm wall) | m | 29 |
| `E` | 207e9 | Steel Young's modulus | Pa | 31 |
| `max_t` | 5 | Dynamic simulation duration | s | 34 |
| `DP_start` | 1 | Time when DP thrust feedback starts | s | 34 |
| `Awp` | 6000 | Vessel waterplane area | m² | 35 |
| `fip` | 1e12 | Vessel restoring parameter used by `gt` | unit and physical derivation not stated in notebook | 35 |
| `tau_qn` | 600,000 | Pipe-water-level control tension input | N | 37 |
| `tau_q_wave` | -900,000 | Wave-derived generalized force input | N as labelled; derivation/RAO source not embedded | 37 |
| `kp` | 29,500 | DP proportional gain | unit convention not stated | 38 |
| `kd` | 25,000 | DP derivative gain | unit convention not stated | 38 |

### Derived geometry and mechanics variables

| Variable | Derivation / role | Unit |
|---|---|---|
| `Ws` | `pipe_weight_per_unit_length * 9.81` | N/m |
| `a` | `Tx / w`, catenary parameter | m |
| `LTD` | `a * arccosh(1 + h/a)`, horizontal touchdown distance | m |
| `x0, y0` | Initial catenary profile | m |
| `s0` | Catenary arc length coordinate | m |
| `l` | Straight-link/chord lengths between catenary nodes | m |
| `q` | Relative link angles; `alpha(q)` gives cumulative link orientation | rad |
| `In` | Vessel yaw/rotation inertia from `mn, Xg, L` | kg·m² |
| `mi` | Segment masses from `l` and reconstructed dry mass per length | kg |
| `EI` | Pipe bending stiffness | N·m² |
| `K` | Link rotational stiffness `EI/l` | N·m/rad |
| `M, C, H, f, g` | Generalized inertia, Coriolis/centrifugal, hydrodynamic damping, elastic and gravity/restoring terms | Matrix/vector units depend on generalized coordinate |
| `us.t, us.y` | `solve_ivp` time and state history | s; state vector |
| `tmp__[:,0]`, `tmp__[:,1]` | Recovered horizontal and vertical top-force components | N (per notebook calculation) |

## 3. Governing equation and code-cell map

The notebook states:

`M(q) q̈ + C(q,q̇) q̇ + H(q,q̇) q̇ + f(q) + g(q) = τ`

| Function / step | v8a cell | v8b cell | Role |
|---|---:|---:|---|
| `catenary_z`, `catenary_length` | 15 | 15 | Initial catenary geometry |
| `alpha`, `Jv`, `Jomega` | 40–44 | 40–44 | Generalized-coordinate geometry/Jacobians |
| `M` | 45 | 45 | Generalized mass matrix |
| `C` | 49 | 49 | Coriolis/centrifugal matrix via `numdifftools.Gradient` |
| `H` | 62 | 62 | Hydrodynamic damping |
| `f` | 66 | 66 | Elastic generalized force |
| `g` | 73 | 73 | Gravity and vessel restoring generalized force |
| `tau` | 85 | 85 | Applied/control/wave generalized force |
| `dp_thrust` | 90 | 95 | DP thrust control |
| `static_func` | 99 | 104 | Static equilibrium residual |
| `dynamic_func` | 120 | 126 | Dynamic equation of motion |
| `solve_ivp` | 122 | 128 | Adaptive time integration |
| Dynamic top-force recovery | 136–152 | 142–160 | Finite-difference acceleration and top-force recovery |

## 4. v8b stinger-specific map and unresolved coupling

v8b adds a rigid circular stinger/roller diagnostic block (cells 90–93):

| Variable | Default | Unit |
|---|---:|---|
| `STINGER_ON` | True | boolean |
| `R_st` | 110 | m |
| `st_start` | 0 | m |
| `n_roll` | 7 | count |
| `roll_pitch` | 5 | m |
| `r_roll` | 0.30 | m |
| `tip_ext` | 1.5 | m |
| `k_roll` | 5e7 | N/m |
| `c_roll` | 2e5 | N·s/m |
| `rho_c` | `r_roll + d0/2` | m |

**Critical source finding:** v8b defines `stinger_state` and `tau_stinger`, and calculates roller reactions/tip clearance for diagnostics. However, the inspected `static_func` (cell 104) and `dynamic_func` (cell 126) assemble the same `f + g - tau` / `-f - g + tau` terms as the no-stinger model; neither adds `tau_stinger`. Therefore the contact force is **not coupled into the static or dynamic equilibrium equations** in the inspected notebook. The page must not claim a validated stinger-contact simulation.

A continuation helper `solve_static` is defined in v8b cell 105, but the subsequent root cell 106 calls `fsolve(static_func, ...)` directly instead of calling `solve_static`. This is another unresolved implementation inconsistency.

## 4A. Dynamic acceleration and top-force recovery audit (v8a)

The inherited solver stores adaptive integration times in `us.t` (cell 122) and transposes the state history into `us_` (cell 123). The inherited post-processing then used one constant `dt` (`dt=max_t/us_.shape[0]`, cell 141), which is not the actual interval for an adaptive `solve_ivp` solution. Cell 142 used this scalar to finite-difference angular velocity and reconstruct the pipe-tip force.

The controlled in-memory adapter now makes the following post-processing-only substitutions:

| Cell | Original behavior | Controlled behavior |
|---:|---|---|
| 141 | `dt=max_t/us_.shape[0]` | `dt=np.diff(t_)`; define interval midpoint `t_force_`; require strictly increasing times |
| 142 | Divide velocity increments by scalar `dt` | Divide each increment by its matching `dt[i]` |
| 146–147 | Plot force against left-end samples `t_[:len(tmp__)]` | Plot against interval midpoint times |
| 149 | Select 3.5–4.0 s using state sample times | Select the same interval using force-recovery midpoint times |

The original equations of motion and `dynamic_func` remain unchanged. The source notebook is not modified. A pure numerical regression helper checks nonuniform time intervals against a known constant-acceleration history.

**Interpretation:** this corrects a time-discretization defect in the inherited post-processing. It does not independently validate the Jacobian force reconstruction, constitutive assumptions, hydrodynamics, initial conditions, or the physical model. Dynamic baseline reproduction and mesh/time-step sensitivity still require long-run execution and review.

## 5. Baseline evidence from saved notebook outputs

These are **stored notebook output snapshots**, not fresh reproducibility runs and not approved engineering results.

### v8a
- Defaults: N=12, submerged mass/length=179.7 kg/m, depth=34 m, horizontal tension=1.515 MN.
- Stored catenary output: LTD=240.95 m, depth at vessel=34.00 m, suspended arc length=244.12 m.
- Stored initial static top-force recovery: horizontal component approximately 1,532,061.91 N; vertical component approximately 2,882.63 N.
- Stored dynamic state array shape: (963, 24), i.e. 963 time samples and 12 angle plus 12 angular-velocity states.
- Stored dynamic top horizontal-force peak in the notebook's selected interval: approximately 1,503,734.43 N.
- Notebook records approximately 26 min 18.56 s for the `solve_ivp` call in its saved execution.

### v8b with stinger
- Defaults: N=42 and same initial catenary inputs.
- Stored stinger diagnostic reports a total roller reaction around 2,042.4 kN and tip clearance around 0.548 m at the static configuration.
- Stored dynamic integration cell 128 ends in `KeyboardInterrupt` inside the `numdifftools` finite-difference evaluation of `C`; no accepted dynamic response baseline is available.

## 6. Numerical audit items before result use

1. The dynamic integrator is called as `solve_ivp(dynamic_func, (0,max_t),q0,args=(q,))` with default adaptive controls; no explicit `rtol`, `atol`, `max_step` or `t_eval` is recorded.
2. The original source notebook still contains `dt = max_t / us_.shape[0]`. The in-memory adapter now replaces this with `np.diff(us.t)` and interval-midpoint force timestamps in cells 141–142, 146–147 and 149. The original notebook remains unchanged; the corrected dynamic result still needs long-run reproduction and review.
3. `C` computes a numerical gradient of `M` with `numdifftools` inside the ODE right-hand side. The saved v8a run takes about 26 minutes; v8b was interrupted. Interactive execution and mesh/time-step studies require runtime/performance assessment.
4. `fip`, `kp`, `kd`, generalized-force sign conventions, RAO wave input, vessel restoring derivation and some reference coordinates need documented units/derivations.
5. The saved v8a dynamic force result remains a historical snapshot. The corrected adapter output must be reproduced, compared with the historical snapshot, and reviewed for mesh/time-step sensitivity before acceptance.

## 7. J-lay source search

The inspected recursive tree for branch `audit/engineering-hardening` contains no J-lay-named file or notebook. Repository code-search queries for `J-lay`, `J Lay pipelay`, `JLAY` and `lay tower` returned no matching source in the available search index (which searches the default-branch code index). This is a bounded repository search, not proof that no source exists elsewhere in the user's files or other repositories. J-lay remains **SOURCE MAPPING REQUIRED**; no S-lay model is relabelled as J-lay.
