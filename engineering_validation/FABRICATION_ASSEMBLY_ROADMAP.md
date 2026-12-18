# Sub-Assembly & Fabrication Drawing — implementation roadmap

## Implemented foundation (initial slice)

- Canonical member IDs are retained when assigning members to user-defined subassemblies.
- Unassigned members are reported; a member cannot be silently omitted from the source model.
- A preliminary member schedule reports member type, profile, material, node-to-node centreline length, and estimated mass.
- A grouped preliminary BOQ reports quantities, total centreline length, and estimated mass by assembly/profile/material/section.
- Initial Streamlit page: `9_Fabrication_Assembly_BOQ.py`.

## Quantity basis and limitations

- PIPE area uses the nominal annulus equation.
- BOX/RHS/SHS area uses a sharp-corner hollow rectangle approximation.
- Default steel density is 7,850 kg/m³; a profile may supply an explicit `density_kg_m3`.
- Reported length is node-to-node centreline length, not fabrication cut length.
- No bevel, cope, saddle, root gap, weld volume, weld consumable, coating, wastage, nesting, or stock-length optimization is calculated.
- Outputs remain `REVIEW REQUIRED`.

## Next implementation stages

1. Add rule-assisted breakdown by jacket leg, elevation/bay, face, and selected member sets; retain manual override.
2. Add assembly 3D isolation/explode view and assembly-level dimensions.
3. Extend the preliminary three-view SVG arrangement sheet into controlled GA sheets, then add member detail, connection detail, weld map, and cutting list.
4. Add verified connection/fabrication geometry before deriving cut lengths, bevels, weld quantities, and fabrication mass.
5. Add material take-off and BOQ export to XLSX/PDF with revision, units, source-model signature, and audit trail.
6. Add drawing register, revision comparison, superseded-document control, and browser regression using a manually built jacket.

No fabrication drawing or BOQ should be released as IFC until geometry, detailing rules, and independent engineering/fabrication review are complete.
