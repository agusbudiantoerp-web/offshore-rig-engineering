# PDE vessel generalized-coordinate mass mapping audit

## Scope

This is an independent algebraic audit of the reviewed notebook's vessel mass transformation. It does not execute the notebook or modify its equations.

## Source convention

The reviewed notebook maps the vessel generalized rates to body-frame velocity with

`J = block_diag(R^T, R^T Π_e)`

and forms the dynamic generalized mass contribution as

`M_generalized = J.T @ M @ J`.

Here `R = Ry(theta) @ Rx(phi) @ Rz(psi)`, and `Π_e` maps Euler rates to spatial angular velocity.

## Independent identities

1. `R` is a proper rotation, so `det(R)=+1`.
2. The translational block has determinant `det(R.T)=1`.
3. `det(Π_e)=cos(phi)`; consequently `det(J)=cos(phi)`.
4. Away from `cos(phi)=0`, `J` is invertible. If the body-frame mass matrix is symmetric positive definite, the congruence transform `J.T M J` is also symmetric positive definite.
5. For generalized rates `qdot`, body rates `nu=J qdot`, and `M_q=J.T M J`, kinetic energy is invariant:
   `0.5*qdot.T*M_q*qdot = 0.5*nu.T*M*nu`.

The isolated module `engineering_validation/pde_vessel_generalized_mass.py` implements these mappings and reports the Jacobian determinant, condition number, and kinetic-energy identity residual. Regression tests use independent positive-definite matrices and source-level assertions against the reviewed notebook.

## Finding and disposition

- The notebook's congruence transformation is algebraically consistent with its stated body-frame Jacobian.
- The Euler-coordinate map has a singularity at `cos(phi)=0` (phi = ±π/2 modulo π). Its conditioning deteriorates as this boundary is approached.
- The notebook does not currently show an explicit preflight guard on this Euler singularity. This is a numerical-coordinate risk, not proof that the current simulation enters the singular region.
- No threshold was imposed on the inherited solver, no coordinate convention was changed, and no engineering result was modified. The helper is diagnostic only and is not wired into production notebook execution.

## Required evidence before any solver-side guard or coordinate change

- Establish the expected physical range of vessel roll angle `phi` from the model and operating envelope.
- Confirm the Euler convention against the hydrodynamic coefficient source and reference frame.
- If the admissible range can approach the singularity, select a justified conditioning threshold or a nonsingular attitude representation and benchmark it against the existing formulation.
- Check the actual vessel trajectory and generalized mass conditioning only after the user authorizes the later solver/notebook execution stage.

## Limitations

These tests establish algebraic identities, not hydrodynamic coefficient provenance, reference-point correctness, physical equation correctness, time-integration stability, or offshore design suitability.


## Input-domain hardening for the independent Euler-kinematics diagnostics

A focused review found that the independent kinematics helpers checked finite Euler rates in the residual functions, but did not consistently reject non-finite Euler angles or malformed vectors in the lower-level public functions. Such inputs could propagate NaN values and produce a NaN diagnostic instead of a clear validation error.

The diagnostic module now centralizes fixed-size finite-vector validation and applies it to rotation construction, Euler-rate mapping, the analytic rate-map derivative, the skew operator, and both finite-difference residual functions. Regression coverage includes NaN/infinite values and malformed vector lengths.

This is diagnostic-input hardening only. It does not alter the reviewed notebook's rotation convention, rate map, vessel equations, solver state, or any engineering result. The notebook remains unexecuted; the physical frame convention and external hydrodynamic coefficient mapping remain separate open verification items.
