# Static pipelay stress diagnostic — finite-range hardening

**Date:** 2026-12-15  
**Branch:** `audit/engineering-hardening`

## Finding

The isolated plane-stress von Mises helper rejected non-finite input components, but directly squaring very large finite values could overflow an intermediate expression. In that case, the helper could return an infinite equivalent stress instead of rejecting a numerically unusable diagnostic result.

## Change

- Reworked the isolated invariant evaluation to scale finite stress components before squaring.
- Explicitly reject an equivalent stress or combined bending-surface stress that exceeds the finite floating-point range.
- Preserve ordinary-range results and large finite results when representable.
- Added regression coverage for direct overflow, overflow in the axial membrane-plus-bending combination, and a large finite stress case.

## Scope and limitations

- This change affects only `engineering_validation/pipelay_stress_diagnostic.py` and its tests.
- The canonical inherited static pipelay solver and all engineering equations/results remain unchanged.
- The helper is not wired into production solver execution.
- This is numerical robustness of the diagnostic calculation, not validation of the live pressure/stress model, omitted shear, coating/load transfer, ovalization, residual stress, or installation allowables.
- No notebook, numerical solver, GA optimization, or Streamlit application was executed.

**Application readiness remains NOT READY.** This narrow helper hardening does not close the outstanding engineering acceptance blockers.
