# API RP 2A-LRFD Implementation Matrix

**Basis:** API Recommended Practice 2A-LRFD, Second Edition, August 2019, reaffirmed July 2024 (the user-supplied reference PDF).

**Selected design format:** LRFD. WSD is not the selected basis for this implementation track.

**Scope boundary:** API RP 2A-LRFD Section 1 applies to fixed steel offshore structures including jackets, caissons, monotowers and towers, and states the applicability limits for related structures. This matrix does not establish compliance or replace project-specific engineering judgement, metocean criteria, geotechnical design, regulatory requirements, or independent review.

## Implementation status

| Workstream | API RP 2A-LRFD reference | Current repository capability | Required work before an API design claim |
|---|---|---|---|
| Design basis and applicability | Sections 1–7 | Geometry/FEM foundation and general audit registers exist | Capture structure type, exposure level, design situations, service life, governing jurisdiction, selected editions, and project assumptions. |
| Pre-service loads | Section 8 | Not established as a complete API load model | Implement lifting, fabrication, loadout, transportation, installation and removal situations as separate traceable load cases. |
| In-place loads and combinations | Sections 9.2–9.11; especially 9.9–9.10 | L-1 Table 9.10-1 factor engine implemented; `api_rp_2a_lrfd_fem.py` superposes solved linear-static FEM response sets for active G1/G2/Q1/Q2/Eo/Do/Ee/De actions; Stage 5 FEM page now exposes action-to-case mapping and API combination controls. | Still requires complete project action mapping, validated derivation of characteristic/environmental and dynamic-equivalent actions, exposure-specific tables for L-2/L-3, and end-to-end benchmark verification. The FEM integration is limited to compatible first-order linear-static results. |
| Accidental and seismic situations | Sections 10–11 | Partial seismic and other diagnostics exist | Implement the applicable ALS and seismic procedures, event definitions, load factors, ductility/RSR checks and acceptance criteria. |
| Structural model and global analysis | Sections 12.1–12.6 | 3D linear elastic Euler-Bernoulli frame FEM, static load cases and basic equilibrium/benchmark tools exist | Audit model idealization, member offsets/rigid links, joint modelling, boundary conditions, local axes, load transfer, analysis type applicability, second-order/nonlinear effects and dynamic requirements against the selected clauses. |
| Tubular member resistance | Sections 13.1–13.9 | Initial Section 13.2.2 axial tension and 13.2.3.1–13.2.3.3 compression/column/local-buckling functions implemented in `api_rp_2a_lrfd_tubular_members.py` for undamaged circular tubulars; FEM axial end-force envelope and Stage 5 member-check UI added. Compression requires no hydrostatic pressure, t ≥ 6 mm, D/t ≤ 120, and explicitly confirmed K/L restraint inputs. | Requires independent analytical/benchmark comparison, verification of FEM end-force sign convention against independent examples, effective-length restraint governance, broader geometry/applicability coverage, and qualified engineering review. Other Section 13 limit states remain unimplemented. |
| Tubular joint resistance | Sections 14.1–14.10 | Joint geometry/solid modelling and mesh utilities exist; these are not joint resistance checks | Implement joint classification, geometry limits, chord/brace interaction, simple and overlapping joint strength, and applicable special joint cases. |
| Other connections | Sections 15.1–15.3 | Preliminary bolt/weld mechanics screening exists; it explicitly excludes full code factors and multiple failure modes | Map API mechanical/grouted connection and clamp provisions separately. Do not label generic bolted/welded plate screening as API tubular-joint compliance. |
| Fatigue | Section 16 | Not established as a complete API fatigue assessment | Implement wave scatter/long-term environment, stress-range extraction, SCFs, S-N curves, damage accumulation, design fatigue factors and relevant inspection assumptions. |
| Foundations | Section 17 | Separate foundation/soil tools may exist but are not validated here as a complete API 2A implementation | Confirm geotechnical basis and normative references; implement pile axial/lateral capacity, group effects, pile wall thickness and applicable shallow foundation checks. |
| Corrosion and materials | Sections 18–19 | Material/profile catalog and basic material properties exist | Add corrosion zones/allowances, material strength groups, toughness classes, temperature, steel specifications and traceable material certificates. |
| Welding, fabrication, QA/QC | Sections 20–21 and Annex E | Geometry and connection-detail utilities exist | Implement weld procedure/inspection requirements, fabrication tolerances, QA/QC records and documentation requirements. |
| Loadout, transport, installation and reuse | Sections 22–23 | Not established as complete workflows | Add distinct construction/installation analyses and reuse/in-service integrity checks. |

## Confirmed equation anchors from the supplied edition

### In-place LRFD load/action combination

Section 9.10.3.2 gives Equation (9.10-1):

`Fd = γf,G1 G1 + γf,G2 G2 + γf,Q1 Q1 + γf,Q2 Q2 + γf,Eo(Eo + γf,D Do) + γf,Ee(Ee + γf,D De)`

The accompanying definitions distinguish permanent actions G1/G2, variable actions Q1/Q2, operating environmental action Eo and its equivalent dynamic action Do, and extreme environmental action Ee and its equivalent dynamic action De. The table of partial factors is Table 9.10-1 and is titled for **in-place situations and exposure level L-1**. The factors must therefore be selected from the correct design situation and exposure level; the L-1 table must not be silently generalized to other exposure levels.

Section 9.9 also distinguishes ULS in-place actions from ALS factors in Section 10 and FLS provisions in Section 16.

### Tubular member resistance anchors

Section 13.2.2, Equations (13.2-1) and (13.2-2), gives the axial tension condition and utilization. It defines representative tensile strength as fy and the axial tensile partial resistance factor γR,t = 1.05.

Section 13.2.3.1, Equations (13.2-3) and (13.2-4), gives the axial compression condition and utilization, with γR,c = 1.18. The representative compressive strength is determined under the applicable subsequent provisions, including column buckling and local buckling. These two factors are not substitutes for resistance factors governing other limit states.

## Section 13.2 initial implementation notes

- Axial tension uses Equations (13.2-1)–(13.2-2), with representative tensile strength fy and γR,t = 1.05.
- Axial compression uses Equations (13.2-3)–(13.2-4), with γR,c = 1.18.
- Column buckling uses Equations (13.2-5)–(13.2-7), taking the smaller Euler stress from the two unbraced axes and requiring explicit K and unbraced lengths.
- Local buckling is a prerequisite: Equations (13.2-8)–(13.2-10), with Cx = 0.3. This initial function blocks t < 6 mm or D/t > 120, consistent with the dimensional range discussed in Annex A.13.2.3.3. Compression under hydrostatic pressure is blocked because the selected column-buckling provision is expressly for its absence.
- FEM combination integration accepts already solved static action result sets; it does not generate Do/De, infer action classification, or combine dynamic histories.

## Repository capability boundary at this checkpoint

- `engineering_validation/geometry/fem_frame.py`: first-order linear elastic 3D frame stiffness formulation; rigid-ended members.
- `engineering_validation/geometry/fem_load_cases.py`: preliminary load generation for DEAD, LIVE, WIND, SEISMIC and WAVE_MORISON; its own module documentation says this is not a substitute for project-specific load derivation or code combinations.
- `engineering_validation/geometry/fem_validation.py`: benchmarks/equilibrium and preliminary screening; module documentation says API RP 2A resistance equations are not implemented.
- `engineering_validation/geometry/structural_mechanics_screening.py`: gross-section/Euler/elastic diagnostics only; explicitly not API or AISC code checks.
- `engineering_validation/connection_design.py`: preliminary bolted/welded connection screening; explicitly excludes multiple code-required checks and does not claim code compliance.

## Release and governance rules

1. Every implemented check must identify clause, equation/table, edition, input assumptions, units, applicability limits, load combination, resistance factor and test evidence.
2. Unsupported or out-of-range conditions must return `NOT IMPLEMENTED`, `OUT OF SCOPE` or `REVIEW REQUIRED`; never silently fall back to a generic mechanics equation.
3. Unit tests and analytical/independent benchmarks are necessary but not sufficient for code validation.
4. No blanket “API compliant” status is permitted until the full applicable design basis, load cases, resistance checks, independent verification and qualified engineering review are complete.
5. Keep all work on `audit/engineering-hardening`; do not merge to `main` without explicit approval.

**Current overall status: REVIEW REQUIRED — API RP 2A-LRFD selected as the design basis; implementation and verification are incomplete.**
