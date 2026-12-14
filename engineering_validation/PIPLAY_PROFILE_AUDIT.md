# Static pipelay profile solver — additional audit findings

## Scope and handling

The inherited solver at `ocean_intella/pipelay_profile_optimization/static_pipelay.py`
and its genetic-algorithm caller are preserved unchanged. A separate guardrail
contract was added at `engineering_validation/pipelay_profile_guardrails.py`.
It checks the legacy geometry's mathematical domains, rejects non-finite or
physically invalid return values, and labels the legacy tension output correctly.

## Demonstrable software/interface findings

1. **Tension unit label mismatch.** The legacy code computes
   `Ttens_tonnef = Ttens/1000` while `Ttens` is assembled in newtons. The
   numerical result is therefore kN, not tonne-force. The new adapter exposes
   it as `tension_kN`; it does not rescale the inherited numerical result.
2. **Invalid-domain propagation.** The legacy geometry uses square roots,
   `arcsin`, `arccos`, divisions by submerged weight, and divisions by
   `1-cos(thetaLO)` without a unified input contract. Invalid geometries can
   therefore propagate NaN/inf or raise low-level numerical errors. The new
   adapter rejects these domains before calling the legacy solver.
3. **GA non-finite fitness handling.** The legacy GA objective only checks
   `numpy.isnan(Ttens_tonnef)`; it does not consistently reject infinities
   or non-finite stress ratios. The isolated fitness contract rejects any
   non-finite result and assigns a large finite penalty.

## Engineering limits

These checks are software/domain guardrails only. They do not establish that
the inherited static pipelay equations, friction law, stress interaction,
load path, or design assumptions are physically correct. No equation was
changed and no engineering output has been recalculated or approved.
