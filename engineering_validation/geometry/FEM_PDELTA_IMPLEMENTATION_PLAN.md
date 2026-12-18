# 3D Frame P-Delta Solver — isolated implementation plan

## Purpose and non-goals

Define a separately callable second-order elastic frame analysis path that reuses the canonical model contract but does not modify or replace the existing first-order linear solver in `fem_frame.py`.

The first implementation is limited to small-displacement, materially linear, geometrically nonlinear frame analysis using an explicitly documented P-Delta formulation. It is not a plastic-collapse solver, imperfection-sensitive buckling solver, shell/solid solver, code resistance check, or substitute for SACS/independent engineering review.

All outputs must remain `PRELIMINARY — REVIEW REQUIRED`.

## Audited baseline

- Existing `assemble_global_stiffness` builds a first-order 3D Euler-Bernoulli frame stiffness matrix with six DOFs per node.
- Existing `solve_displacements` solves the linear system once and checks the free-DOF residual.
- Existing `beam_column_geometric_stiffness_2d` provides an isolated signed 4x4 Hermite beam-column geometric stiffness kernel.
- Existing column eigenvalue benchmarks cover pinned-pinned, fixed-free, fixed-pinned and fixed-fixed ideal prismatic columns, plus an Euler nondimensional slenderness sweep.
- None of the above constitutes an assembled 3D P-Delta equilibrium solver.

## Proposed isolated API

Create a new module, `fem_pdelta.py`, with a public entry point conceptually shaped as:

```python
solve_pdelta_load_steps(
    model,
    load_case,
    restraints,
    load_factors,
    *,
    max_iterations,
    displacement_tolerance,
    force_residual_tolerance,
    line_search,
)
```

The exact API must be finalized against the existing `fem_load_cases.py` load-case data contract before implementation. Do not change the current linear solver's public API.

Return, for every converged load step:
- applied load factor;
- global displacement vector and per-joint six-DOF displacement mapping;
- member axial force used to form geometric stiffness, with sign convention;
- iteration count and displacement-increment norm;
- normalized free-DOF force residual;
- global force and moment equilibrium residuals;
- convergence state and any numerical warning.

A failed step must not be reported as converged. If a load step fails, stop or return a clearly marked partial result; never silently accept the last iterate.

## Formulation decisions required before coding

1. **Kinematics and scope:** document whether the formulation is total-Lagrangian or updated-Lagrangian, and whether rotations are treated with a small-rotation approximation. The initial solver must state its validity range and must not imply large-rotation capability.
2. **Element tangent:** derive a complete local 12x12 geometric stiffness matrix for the 3D Euler-Bernoulli frame element. The two transverse bending planes, local DOF ordering, signs and coupling assumptions must be independently checked. Do not simply place one 4x4 block twice without deriving the DOF mapping and sign transformations.
3. **Axial force recovery:** define the element axial force from the current trial state and confirm compression-negative / tension-positive convention consistently with the existing kernel.
4. **Global assembly:** transform each local geometric tangent with the same verified local-to-global transformation convention as the elastic stiffness; assemble `K_T = K_E + K_G` (or the mathematically equivalent residual tangent for the selected formulation).
5. **Residual vector:** define internal force and external load vectors consistently, including equivalent nodal actions from member loads. Use the existing load-case builder/solver only as a reference for data contracts; do not reuse a first-order response as if it were a second-order solution.
6. **Load stepping:** apply explicit monotonic load factors. A step is accepted only after both displacement-increment and force-equilibrium criteria pass.
7. **Convergence controls:** set independent absolute/relative tolerances, maximum iterations, optional damped Newton/line-search policy, and deterministic failure reporting. No automatic tolerance relaxation.
8. **Stability handling:** detect singular/ill-conditioned tangents and report loss of numerical equilibrium separately from code-based buckling resistance. Do not continue through a singular tangent without a validated continuation method.

## Required independent verification sequence

### A. Element-level checks
- 3D geometric stiffness matrix symmetry and finite values.
- Correct zero-axial-force limit.
- Linear scaling with axial force.
- Tension/compression sign reversal.
- Invariance under rigid rotation of the member's global orientation.
- Independent coefficient/reference comparison for both transverse bending planes and DOF ordering.

### B. Single-member structural benchmarks
- Axially loaded straight member: second-order lateral response should reduce to first-order response as axial force tends to zero.
- Cantilever with transverse tip load and compressive axial load: compare against an independently derived beam-column solution, including deflection amplification and sign convention.
- Pinned and fixed end cases: retain the existing Euler eigenvalue tests as a separate reference; do not treat eigenvalue agreement alone as proof of nonlinear equilibrium convergence.

### C. Frame-level benchmarks
- One-bay portal frame under vertical and lateral loads, with independent reference displacements, member end forces and support reactions.
- A 3D space frame with biaxial bending and torsion to test orientation transforms.
- Load-factor refinement and iteration-tolerance sensitivity.
- Global force and moment closure at every accepted load step.

### D. Regression and fail-closed behavior
- Existing first-order FEM benchmark outputs must remain unchanged.
- New P-Delta tests must not mutate canonical model data or cached first-order results.
- Unstable/unrestrained models, non-finite inputs, invalid load steps, singular tangents and nonconverged iterations must fail explicitly.
- Browser and Streamlit startup regressions remain required if a UI is later added; do not expose the solver in the user interface before its numerical gates pass.

## Acceptance gates

A P-Delta implementation may be considered numerically ready for a controlled engineering review only after:
- element-level independent checks pass;
- single-member and frame benchmarks pass with documented tolerances;
- load-step and iteration convergence studies are stable;
- global force and moment equilibrium close at each accepted step;
- the complete existing first-order regression suite remains green;
- the method assumptions and exclusions are visible in reports.

Even after these gates, outputs remain `REVIEW REQUIRED` pending independent engineering validation and approval.

## Explicit exclusions for the first release

- material yielding/plasticity, residual stresses and fabrication imperfections;
- initial crookedness, notional loads and code-specific stability factors;
- post-buckling, snap-through, arc-length continuation and dynamic instability;
- shear-deformable Timoshenko members, warping torsion and semi-rigid joints;
- plate, shell and solid elements;
- API RP 2A, ISO 19902 or AISC code resistance certification;
- automatic design/fabrication/IFC release.

## Immediate next action

Implement only the independently derived 3D element geometric-stiffness matrix and its unit/reference tests in a new module. Do not yet implement global equilibrium iteration. Proceed to assembly and Newton load stepping only after the element matrix, orientation invariance, and single-member beam-column benchmarks are CI-green.
