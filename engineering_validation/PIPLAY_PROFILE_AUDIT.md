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


## Direction-of-travel scope is not an explicit input

The canonical legacy routine hard-codes the positive `mu_roller` contributions in three nested `T2` roller-arc evaluations and in the firing-line term `LFL*Wair*(sin(thetaPT) + mu_roller*cos(thetaPT))`. The nested recurrence denominator is `1 - mu_roller*sin((phi1-phi2)/2)`, so its numerical value also changes when the supplied angle order is reversed. The function accepts no sliding/travel-direction selector and the live `StaticAnInput` schema likewise exposes only a non-negative friction coefficient.

The legacy solver's own output comment describes the top-tension calculation as the requirement to “recover pipe onboard”, while the live tool description presents the function generically as static analysis for offshore pipelay. This is evidence that the inherited friction signs may encode one operating direction, but it is not sufficient to prove which contact-face/friction convention is intended at every roller or that the equations are valid for deployment and recovery alike.

**Disposition:** direction-of-travel applicability remains unresolved. Before presenting the tool as direction-independent, the model owner must supply a free-body derivation for the pipe on each curved segment, identify the positive tangent/normal directions and roller reaction, state the pipe sliding direction, and reconcile the firing-line friction term with the three `T2` recurrences. A reverse-direction case must be derived and independently benchmarked rather than implemented by simply negating `mu` without derivation. No inherited equation or UI input was changed.
