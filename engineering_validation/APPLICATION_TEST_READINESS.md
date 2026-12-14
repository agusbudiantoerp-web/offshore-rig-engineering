# Application test readiness gate

**Status: NOT READY FOR USER APPLICATION TESTING**

This gate prevents the Streamlit interface from being treated as ready merely because source checks or unit tests pass.

## Completed application-source hardening

- Chat invocation is gated by an explicit submitted prompt.
- Conversation history is session-local and passed explicitly; the previous shared hard-coded checkpointer thread is removed.
- User-facing errors no longer echo raw exception details.
- API keys can be supplied through a local ignored config file, environment variable or Streamlit Secrets.
- Runtime dependency manifest and deployment instructions are tracked.
- The live tool schema accepts finite floating-point engineering inputs and applies shared pipelay preflight before inherited equations.
- Static source regression tests cover these contracts.

## Numerical/engineering blockers

- PDE seabed contact force is still excluded from static and dynamic residual assembly. The governing source includes contact resistance and a contact potential; the correct discrete boundary-vs-distributed contribution must be derived.
- PDE static vessel restoring is computed but commented out. Whether the static vessel pose is fixed or free must be established.
- Static PDE equilibrium has no physically scaled residual acceptance tolerance. Raw force/moment residual norms cannot be compared using an arbitrary single threshold.
- Static pipelay finite-friction recurrence remains unverified; only the frictionless limit has an independent benchmark.
- Static pipelay stress interaction algebra is checked, but omitted shear, external-pressure transfer, coating interaction and installation allowables remain unresolved.
- Monopod frequency-dependent roots are conditional on an unconfirmed interpretation of the empirical soil-fit functions; the stiffness matrix symmetry/coupling still needs source derivation.

## Gate before user testing

1. Close or explicitly disposition each load-path/model-form blocker above with source-backed derivation.
2. Define physically meaningful characteristic scales and acceptance criteria for static equilibrium.
3. Add independent numerical benchmarks for the unresolved finite-friction and stress/pressure formulations.
4. Obtain green CI on the final branch head.
5. Only then run a controlled Streamlit startup/tool-call smoke test in a preview deployment, with credentials supplied through secrets and no production design case.
6. After that smoke test passes, notify the user that application testing can begin.

Unit tests, AST/source checks and helper-level analytical identities are not application runtime tests, numerical solver validation, engineering verification, or design approval. Do not merge the draft PR or deploy to production without explicit approval.
