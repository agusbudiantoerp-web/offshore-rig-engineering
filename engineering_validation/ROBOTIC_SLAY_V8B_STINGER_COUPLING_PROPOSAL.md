# S-lay v8b stinger coupling — controlled change proposal

**Status:** AUDIT COMPLETE / IMPLEMENTATION NOT AUTHORIZED BY THIS DOCUMENT  
**Source:** `ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb`  
**Source blob:** `68cce5ff9f1707234804ee3b88e380c90ad69059`  
**Assessment:** `REVIEW REQUIRED`

## 1. Finding

The notebook defines a stinger geometry, roller contact state and a generalized contact force:

- Cell 90: stinger and roller parameters (`R_st`, `n_roll`, `roll_pitch`, `k_roll`, `c_roll`).
- Cell 91: roller centres and tip geometry.
- Cell 92: point and stinger Jacobians, closest-point projection, `stinger_state(q,dq)`, and `tau_stinger(q,dq)`.
- Cell 104: `static_func(q)` residual; it currently includes the inherited `tau(...)` only.
- Cell 105: `solve_static(...)` continuation helper for ramping roller stiffness.
- Cell 106: actual static initialization currently calls `fsolve(static_func, ...)` directly rather than the continuation helper.
- Cell 126: `dynamic_func(t,Q,q)`; it currently includes `tau(...)` only and omits `tau_stinger(...)`.
- Cell 128: dynamic integration.
- Cell 155: post-hoc roller reaction and tip-clearance history, which does not feed contact force back into the pipe dynamics.

The current v8b result therefore describes a stinger diagnostic laid over the pipe solution, not a coupled stinger/pipe solver. The saved dynamic notebook run was interrupted inside the expensive `numdifftools` evaluation of `C`; there is no accepted dynamic baseline.

## 2. Proposed force assembly and sign convention

The source helper defines `tau_stinger(q,dq)` as a generalized contact force on the pipe/stinger coordinates. Its roller contact contribution is constructed from relative virtual work:

`Q_contact = (J_pipe - J_roller)^T (F_n n)`

where `n` points from roller centre toward the closest pipe centreline point. The contact penalty is one-sided and currently defined in the source helper by `max(k_roll*penetration - c_roll*normal_relative_velocity, 0)`.

The candidate residual changes, subject to independent sign verification, are:

- Static equilibrium: `static_func(q) = f + g - tau_pipe - tau_stinger(q, 0)`.
- Dynamic acceleration right-hand side: add `+ tau_stinger(q, dq)` beside the existing external `+ tau(...)` term before solving with `M^{-1}`.

This sign follows the current residual convention: external generalized forces are subtracted in the static residual and added to the dynamic right-hand side. It must still be verified by a one-contact analytical virtual-work test and an equal/opposite vessel-reaction audit before implementation is accepted.

## 3. Controlled implementation boundary

Only an in-memory notebook copy may be changed initially. The original v8b notebook remains immutable.

Proposed changed cells:
- Cell 104: assemble the static contact generalized force.
- Cell 106: call the existing stiffness-continuation helper `solve_static` rather than bypassing it with a direct stiff-penalty root solve.
- Cell 126: assemble the dynamic contact generalized force.
- Cell 128: retain the original integrator initially; only expose solver tolerances and `max_step` through an adapter after static contact tests pass.

No changes are proposed to `M`, `C`, `H`, `f`, `g`, the base `tau` model, or the stinger geometry/Jacobian equations during the first coupling patch.

## 4. Required regression and acceptance gates

1. **No-contact equivalence:** with `STINGER_ON=False`, static residual and dynamic acceleration must match v8a/base v8b within numerical tolerance.
2. **One-contact sign test:** a prescribed single roller penetration and normal direction must produce a generalized force with the expected virtual-work sign.
3. **Action/reaction:** pipe and vessel generalized contact work must balance for the internal contact pair.
4. **Static equilibrium:** continuation converges from a soft to target roller stiffness; residual norm and contact penetration are reported.
5. **Contact complementarity:** no tensile roller force; no force outside contact; damping acts only in the closing direction.
6. **Mesh resolution:** report links covering the stinger arc and perform at least three mesh levels; do not accept a mesh with fewer than the reviewed minimum number of links on the stinger.
7. **Dynamic energy/response:** verify bounded response, time-step convergence and force continuity around contact activation/deactivation.
8. **Regression fixture:** record source SHA, inputs, solver controls, roller force histories, tip clearance, pipe-tip tension, static residual and runtime.
9. **Independent benchmark:** compare a reduced single-link / single-contact configuration against a separately derived analytical or independently coded result.

## 5. Known risks to resolve before coupling

- The current contact law is a penalty formulation; stiffness can make the ODE numerically stiff and worsen conditioning.
- `closest_on_polyline` switches active segments discontinuously at closest-point changes; this can introduce nonsmooth forces.
- The stinger frame rotates with the last pipe-link angle; this is a modelling assumption that must be confirmed against the actual vessel/stinger kinematics.
- The static initialization currently bypasses the continuation function despite that helper being present.
- The current post-processing computes roller forces after the dynamic solution; these plots cannot be interpreted as coupled dynamic contact response until the force is assembled into `dynamic_func`.
- The source's finite-difference `C` calculation is computationally expensive and caused the saved dynamic execution to be interrupted.

## 6. Current disposition

`BLOCKED_NOT_COUPLED` until the controlled adapter, force sign tests, no-contact equivalence, static convergence, mesh/time-step sensitivity and independent reduced benchmark are completed. Do not publish roller reaction or tip-clearance histories as dynamic design results before these gates pass.
