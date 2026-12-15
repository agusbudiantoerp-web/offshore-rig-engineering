# Static Pipelay Solver — Static Source Audit (Preliminary)

**Branch:** `audit/engineering-hardening`  
**Scope:** read-only inspection of `ocean_intella/pipelay_profile_optimization/static_pipelay.py`, the pre-flight guardrails, and the validated adapter.  
**Status:** preliminary static review only. No numerical solver, Streamlit workflow, or notebook was executed. No engineering equation was changed.

## Confirmed findings

### 1. Tension output naming is inconsistent with its unit — medium severity

In `static_pipe_lay`, the source computes:

```python
Ttens_tonnef = Ttens/1000 # [kN]
...
return Ttens_tonnef, TTS_ratio, TopS_ratio
```

The inline unit comment identifies the returned quantity as **kN**, while the variable name says **tonnef**. Since `Ttens` is assembled from weight-per-length times length plus tensions, its source-level unit is force (N); dividing by 1000 gives kN, not tonne-force.

The current validated adapter correctly treats the first returned value as kN and converts it to tonne-force using 9.80665 kN per tonne-force. However, direct callers of the legacy function could mislabel the returned number.

**Safe follow-up:** rename the local variable and clarify the function's return contract in a separately reviewed change. Do not change the numeric calculation.

### 2. Legacy solver has no explicit input/result validation — medium severity

The legacy function directly evaluates NumPy square roots, inverse trigonometric functions, and divisions. It does not itself reject non-finite inputs, impossible geometric domains, zero/negative submerged weight, or non-finite outputs.

The new adapter screens selected input domains before calling it and rejects non-finite or negative returned values afterwards. This protection applies only to callers that use the adapter; direct calls to `static_pipe_lay` bypass it.

**Safe follow-up:** keep production calls routed through the adapter and identify any direct call sites before considering changes.

### 3. Stress ratios are calculations, not acceptance checks — confirmed scope limitation

The legacy solver divides calculated stress measures by `SMYS` and returns touchdown and maximum barge ratios. The function does not implement a governing design-code acceptance workflow, nor does it encode project-specific allowable limits or load combinations.

The adapter's `PRELIMINARY_ONLY_NOT_FOR_DESIGN_OR_OPERATIONS` status and the UI's human-review warnings must remain. A ratio below 1.0 must not be presented as proof of design acceptance.

## Items requiring engineering evidence — not classified as defects

- The inherited roller-friction recurrence and its applicability to deployment versus recovery require derivation and benchmark evidence.
- The stress interaction expressions, pressure-transfer assumptions, and omission of shear require comparison against the intended design basis.
- The numerical model's assumptions for submerged weight, stinger geometry, and tension distribution require independent reference cases.
- Notebook workflows and other offshore structural solvers have not been audited in this pass.

## Next verification steps

1. Inventory every call site of `static_pipe_lay`; ensure production paths cannot bypass pre-flight and post-result checks.
2. Reconcile the tension unit contract with documentation and all callers, without changing computed values.
3. Build independent, traceable benchmark cases from a documented reference or hand calculation before numerical solver execution is authorized.
4. Review notebook cells, inputs, units, boundary conditions, and plotted outputs separately.
5. Only after the static audit and benchmark basis are complete, run controlled solver tests and then the Streamlit UI test.

## Explicit exclusions

This audit does **not** certify solver correctness, code compliance, design adequacy, offshore operational readiness, or the accuracy of any example result.
