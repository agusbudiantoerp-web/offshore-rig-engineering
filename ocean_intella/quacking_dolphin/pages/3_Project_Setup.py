"""Shared project setup and input-register page for Ocean Intella.

This page records project metadata and declared input provenance only. It does
not execute engineering solvers or certify the suitability of any input.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import streamlit as st

st.title("Ocean Intella — Shared Project Setup & Input Register")
st.caption("ONE PROJECT REGISTER · THREE ENGINEERING DOMAINS · TRACEABLE SOLVER RUNS")

st.warning(
    "Enter approved project information only. This register does not validate "
    "engineering adequacy, replace design-basis review, or authorize offshore work. "
    "Do not treat example values as project data."
)

with st.form("project_setup_form"):
    st.subheader("1. Project identification")
    c1, c2 = st.columns(2)
    with c1:
        project_name = st.text_input("Project name", placeholder="e.g. Offshore Development — Package A")
        project_code = st.text_input("Project / contract number", placeholder="Client-assigned reference")
        client = st.text_input("Client / asset owner")
    with c2:
        facility_type = st.selectbox(
            "Facility / installation type",
            [
                "Jack-up rig", "Fixed-leg jacket", "Offshore platform",
                "Robotic S-lay pipelay spread", "J-lay pipelay spread",
                "Riser / umbilical installation", "Lifting / tandem lifting operation",
                "OTEC / PDE pipeline", "Onshore pipe rack", "Other / not yet defined",
            ],
        )
        project_phase = st.selectbox(
            "Project phase",
            ["Concept", "FEED", "Detailed engineering", "Fabrication", "Installation", "Operation / assessment"],
        )
        revision = st.text_input("Register revision", value="A")

    st.subheader("2A. Offshore structural design classification")
    api_design_basis = st.selectbox(
        "Offshore structural design basis",
        ["Not selected", "API RP 2A-LRFD (2nd Edition, 2019; reaffirmed 2024)", "Other / project-specific"],
        help="API LRFD load-combination factors require an explicitly declared exposure level.",
    )
    exposure_level = st.selectbox(
        "API RP 2A-LRFD exposure level",
        ["Not confirmed", "L-1", "L-2", "L-3"],
        help="The currently encoded Table 9.10-1 factors apply to L-1 only. L-2/L-3 are blocked pending applicable factors.",
    )

    engineering_domains = st.multiselect(
        "Engineering domains included in this project",
        [
            "Offshore Structural Engineering",
            "Offshore Installation Engineering",
            "Onshore Structural Engineering",
        ],
        default=["Offshore Installation Engineering"],
        help="One project may include more than one engineering domain. Domain solvers remain separate.",
    )

    st.subheader("2. Design-basis references")
    c3, c4 = st.columns(2)
    with c3:
        design_basis_ref = st.text_input("Design-basis document reference")
        metocean_ref = st.text_input("Metocean / environmental data reference")
    with c4:
        structural_ref = st.text_input("Structural drawings / model reference")
        geotechnical_ref = st.text_input("Geotechnical report reference")

    st.subheader("3. Input provenance and review")
    input_status = st.selectbox(
        "Input maturity",
        ["Not supplied", "Draft / preliminary", "Client-issued", "Approved for design"],
    )
    reviewer = st.text_input("Responsible reviewer (name / role)")
    review_date = st.date_input("Review date", value=date.today())
    limitations = st.text_area(
        "Assumptions, exclusions, and open items",
        placeholder="Record missing data, unresolved assumptions, and required independent checks.",
    )
    submitted = st.form_submit_button("Save shared project register to this session", type="primary")

if submitted:
    if not project_name.strip():
        st.error("Project name is required before the register can be saved.")
    elif not engineering_domains:
        st.error("Select at least one engineering domain.")
    else:
        record = {
            "schema_version": "1.1",
            "record_type": "ocean_intella_shared_project_setup_and_input_register",
            "project": {
                "name": project_name.strip(),
                "code": project_code.strip(),
                "client": client.strip(),
                "facility_type": facility_type,
                "engineering_domains": engineering_domains,
                "phase": project_phase,
                "revision": revision.strip(),
                "offshore_structural_design_basis": api_design_basis,
                "api_rp_2a_lrfd_exposure_level": exposure_level,
            },
            "design_basis_references": {
                "design_basis": design_basis_ref.strip(),
                "metocean": metocean_ref.strip(),
                "structural_model": structural_ref.strip(),
                "geotechnical": geotechnical_ref.strip(),
            },
            "input_governance": {
                "maturity": input_status,
                "reviewer": reviewer.strip(),
                "review_date": review_date.isoformat(),
                "assumptions_and_open_items": limitations.strip(),
                "engineering_approval_status": "NOT ESTABLISHED BY THIS REGISTER",
                "api_exposure_level_confirmed": exposure_level in {"L-1", "L-2", "L-3"},
            },
            "created_or_updated_utc": datetime.now(timezone.utc).isoformat(),
            "limitations": [
                "Metadata and reference register only; no solver execution.",
                "Document references and input maturity are user-declared and not independently verified.",
                "No design approval, code compliance, fitness-for-purpose, or operational authorization is provided.",
            ],
        }
        st.session_state["offshore_rig_project_register"] = record
        st.success("Shared Ocean Intella project register saved in the current Streamlit session.")

record = st.session_state.get("offshore_rig_project_register")
if record:
    st.divider()
    st.subheader("Current shared project register")
    project = record["project"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Project", project["name"])
    m2.metric("Facility / installation", project["facility_type"])
    m3.metric("Input maturity", record["input_governance"]["maturity"])
    st.write("**Engineering domains:** " + ", ".join(project.get("engineering_domains", [])))
    missing_refs = [
        label for label, value in record["design_basis_references"].items() if not value
    ]
    if missing_refs:
        st.info("References still missing: " + ", ".join(missing_refs))
    else:
        st.success("All four document-reference fields have been populated; their validity is not verified.")
    st.json(record)
    filename = (project["code"] or project["name"]).strip().lower().replace(" ", "_")
    st.download_button(
        "Download shared project register (JSON)",
        data=json.dumps(record, indent=2, ensure_ascii=False).encode("utf-8"),
        file_name=f"{filename}_project_register.json",
        mime="application/json",
    )
    st.caption(
        "Session storage is temporary. Download the JSON register to retain a copy. "
        "Persistent database storage and multi-user revision control are not yet implemented."
    )
else:
    st.info("No shared project register has been saved in this session. Complete the form to create one.")

st.subheader("Next engineering workflow")
st.markdown(
    """
    1. Confirm the project design basis and approved source documents.
    2. Select the engineering domain workspace while retaining this project identity.
    3. Enter solver-specific inputs with explicit units and provenance.
    4. Run domain-specific solvers through their controlled adapters.
    5. Export the calculation record and independently verify engineering results.
    """
)
