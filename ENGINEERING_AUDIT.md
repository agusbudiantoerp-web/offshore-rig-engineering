# Offshore Rig Engineering — Initial Code Audit

**Audit target:** inherited Ocean Intella source in this repository  
**Audit branch:** `audit/engineering-hardening`  
**Audit type:** static source review plus new pre-flight guardrail tests  
**Status:** preliminary; not a design approval, independent code verification, or class/flag acceptance.

## Executive summary

The inherited project is primarily a research codebase for offshore pipelay statics/dynamics, selected lifting studies, and simplified offshore-platform response examples. It is not a complete offshore drilling-rig design, structural integrity, jack-up site assessment, or certification package. The platform notebook named `three_legged_jackup_rig.ipynb` is a simplified single-leg response calculation and must not be represented as a complete jack-up assessment.

The first code review identified material risks in the legacy static pipelay path. A separate validation guardrail layer and unit tests have been added without rewriting the inherited solver. The legacy solver remains unchanged so the audit trail and upstream comparison are preserved.

## Findings

| ID | Severity | File / area | Finding | Required treatment |
|---|---|---|---|---|
| OI-001 | High | `static_pipelay.py` | Geometry uses `sqrt`, `arcsin`, and `arccos` without explicit domain validation. Invalid inputs can raise exceptions or produce NaN. | New pre-flight geometry checks added; keep regression cases and add solver-level tests. |
| OI-002 | High | `static_pipelay.py` | Output variable `Ttens_tonnef` is calculated as `Ttens / 1000`. Since the force path is in N, this is kN, not tonne-force. | New adapter utility labels the legacy result kN and converts to tonne-force using standard gravity. Do not change legacy function silently. |
| OI-003 | High | `static_pipelay.py` | Formula uses `RTD = H/Wsub`; zero/negative submerged weight can cause division by zero or invalid physical state. | Guardrail calculates submerged mass per unit length and rejects non-positive values. Model assumptions still require engineering review. |
| OI-004 | High | `static_pipelay.py` | No general finite-value, positivity, wall-thickness, chord, or friction-denominator checks. | Input validation module and unit tests added. |
| OI-005 | Medium | `pipelay_profile_ga_optimization.py` | Optimizer handles NaN only for tension; infinite values and NaN stress ratios can pass through comparison logic. | Add finite checks and explicit infeasible-individual handling before using optimizer for engineering decisions. |
| OI-006 | Medium | `pipelay_profile_ga_optimization.py` | DEAP creator classes are created at import time; repeated imports/reloads in notebooks can raise duplicate creator warnings/errors. | Move class registration behind idempotent setup or use unique guarded registration. |
| OI-007 | High | `pipelay_profile_ga_optimization.py` | Objective minimizes tension with hard-coded pipe/environment values and fixed stress thresholds; no documented design code, load-case envelope, uncertainty, or independent constraint validation. | Treat as exploratory optimization only; externalize inputs and validate all constraints independently. |
| OI-008 | High | `quacking_dolphin/logic.py` | LLM tool schema declares most engineering quantities as integers although physical inputs can be fractional. | Change to finite constrained floats in a reviewed API revision. |
| OI-009 | High | `quacking_dolphin/app.py` | `prompt` is created only when chat input is present but agent invocation is outside that conditional block; first render can reference an undefined variable. | Fix UI control flow and add app smoke tests before deployment. |
| OI-010 | Medium | `offshore_platforms/three_legged_jackup_rig.ipynb` | Example mixes US customary inputs (ft, lb, slugs) with wave height entered in metres; no explicit conversion is visible at the input boundary. | Normalize units and document the equation/system of units before reuse. |
| OI-011 | High | `offshore_platforms/fixed_leg_platform.ipynb` | Notebook contains hard-coded modal frequencies and wave parameters alongside calculated values; some intermediate calculations use one variable while later expressions use another. | Rebuild as a deterministic module with traceable inputs, solver residual checks, and independent benchmark. |
| OI-012 | High | Entire repository | No top-level dependency lock/requirements manifest or automated test suite was found in the repository tree at audit time. | Establish reproducible environment and CI before accepting numerical changes. |

## Scope and engineering limitations

1. The new checks are pre-flight software guardrails; they do not prove the legacy equations are correct.
2. No claim is made that the inherited notebooks comply with API, ISO, DNV, ABS, or other class/industry standards.
3. No independent benchmark dataset, hand calculation pack, convergence study, mesh/time-step study, or class-approved comparison has yet been supplied.
4. No drilling derrick, substructure, drill floor, BOP handling, riser tensioner, marine riser, preload, punch-through, air gap, leg penetration, spudcan/soil interaction, or site-specific jack-up assessment has been verified.
5. Outputs must remain marked **RESEARCH / PRELIMINARY — NOT FOR DESIGN OR OPERATIONS** until the validation register is closed by competent independent engineering review.

## Change control

The inherited calculation source files are intentionally unchanged in this audit commit. New checks live in `engineering_validation/`; automated tests live in `tests/`. Findings are recorded here so the source author’s original work remains distinguishable from the audit layer.
