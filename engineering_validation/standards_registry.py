"""Extensible global engineering standards catalogue and implementation gate.

A catalogue entry is not evidence of code implementation. Numerical code checks
must be added and independently verified clause-by-clause before a standard can
be marked IMPLEMENTED.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Standard:
    code: str
    title: str
    discipline: str
    role: str
    scope: str
    implementation: str = "CATALOG_ONLY"
    note: str = "Catalogue entry only; no code-specific numerical provisions are implemented."


# Deliberately broad starter catalogue, not an exhaustive list of every national,
# sectoral or owner standard. Editions must be selected against the contract.
_STANDARDS = (
    Standard("SNI 1729", "Spesifikasi untuk bangunan gedung baja struktural", "STRUCTURAL", "DESIGN", "Steel building structures"),
    Standard("SNI 1727", "Beban desain minimum dan kriteria terkait untuk bangunan gedung dan struktur lain", "LOADING", "LOADS", "Building and other structures"),
    Standard("SNI 1726", "Tata cara perencanaan ketahanan gempa", "LOADING", "LOADS", "Seismic actions"),
    Standard("SNI 2847", "Persyaratan beton struktural", "STRUCTURAL", "DESIGN", "Concrete structures"),
    Standard("SNI 7971", "Struktur baja canai dingin", "STRUCTURAL", "DESIGN", "Cold-formed steel"),
    Standard("AISC 360", "Specification for Structural Steel Buildings", "STRUCTURAL", "DESIGN", "Steel structures"),
    Standard("AISC 341", "Seismic Provisions for Structural Steel Buildings", "STRUCTURAL", "DESIGN", "Seismic steel structures"),
    Standard("AISC 303", "Code of Standard Practice for Steel Buildings and Bridges", "FABRICATION", "EXECUTION", "Fabrication and erection practice"),
    Standard("ASCE 7", "Minimum Design Loads and Associated Criteria for Buildings and Other Structures", "LOADING", "LOADS", "Environmental and structural loads"),
    Standard("ACI 318", "Building Code Requirements for Structural Concrete", "STRUCTURAL", "DESIGN", "Concrete structures"),
    Standard("AWS D1.1", "Structural Welding Code—Steel", "WELDING", "FABRICATION", "Structural steel welding"),
    Standard("AWS D1.2", "Structural Welding Code—Aluminum", "WELDING", "FABRICATION", "Aluminium welding"),
    Standard("RCSC Specification", "Specification for Structural Joints Using High-Strength Bolts", "BOLTING", "CONNECTION", "High-strength bolted joints"),
    Standard("API RP 2A-WSD", "Planning, Designing, and Constructing Fixed Offshore Platforms—WSD", "OFFSHORE", "DESIGN", "Fixed offshore platforms"),
    Standard("API RP 2A-LRFD", "Planning, Designing, and Constructing Fixed Offshore Platforms—LRFD", "OFFSHORE", "DESIGN", "Fixed offshore platforms"),
    Standard("API 2C", "Offshore Pedestal-mounted Cranes", "OFFSHORE", "EQUIPMENT", "Offshore cranes"),
    Standard("API 2D", "Operation and Maintenance of Offshore Cranes", "OFFSHORE", "OPERATIONS", "Offshore cranes"),
    Standard("ISO 19900", "Petroleum and natural gas industries—General requirements for offshore structures", "OFFSHORE", "DESIGN", "Offshore structures"),
    Standard("ISO 19901", "Petroleum and natural gas industries—Specific requirements for offshore structures", "OFFSHORE", "DESIGN", "Offshore structural actions and design"),
    Standard("ISO 19902", "Petroleum and natural gas industries—Fixed steel offshore structures", "OFFSHORE", "DESIGN", "Fixed steel offshore structures"),
    Standard("DNV-ST-0126", "Support structures for wind turbines", "OFFSHORE", "DESIGN", "Offshore wind support structures"),
    Standard("DNV-RP-C203", "Fatigue design of offshore steel structures", "FATIGUE", "DESIGN", "Offshore steel fatigue"),
    Standard("DNV-RP-C201", "Buckling strength of plated structures", "STRUCTURAL", "DESIGN", "Plate buckling"),
    Standard("DNV-ST-N001", "Marine operations and marine warranty", "MARINE", "OPERATIONS", "Marine operations"),
    Standard("EN 1990", "Eurocode—Basis of structural design", "STRUCTURAL", "BASIS", "Structural reliability basis"),
    Standard("EN 1991", "Eurocode 1—Actions on structures", "LOADING", "LOADS", "Actions on structures"),
    Standard("EN 1993", "Eurocode 3—Design of steel structures", "STRUCTURAL", "DESIGN", "Steel structures"),
    Standard("EN 1997", "Eurocode 7—Geotechnical design", "GEOTECHNICAL", "DESIGN", "Geotechnical design"),
    Standard("EN 1998", "Eurocode 8—Design of structures for earthquake resistance", "LOADING", "LOADS", "Seismic design"),
    Standard("EN 1090", "Execution of steel structures and aluminium structures", "FABRICATION", "EXECUTION", "Execution and conformity"),
    Standard("ASME BPVC VIII", "Boiler and Pressure Vessel Code—Pressure Vessels", "PRESSURE", "DESIGN", "Pressure vessel design"),
    Standard("ASME B31.3", "Process Piping", "PIPING", "DESIGN", "Process piping"),
    Standard("ASME B31.8", "Gas Transmission and Distribution Piping Systems", "PIPING", "DESIGN", "Gas pipelines"),
    Standard("ASTM A36/A36M", "Carbon Structural Steel", "MATERIAL", "MATERIAL", "Structural steel material specification"),
    Standard("ASTM A572/A572M", "High-Strength Low-Alloy Columbium-Vanadium Structural Steel", "MATERIAL", "MATERIAL", "Structural steel material specification"),
    Standard("ASTM A992/A992M", "Structural Steel Shapes", "MATERIAL", "MATERIAL", "Structural steel material specification"),
    Standard("ASTM A325/A325M", "Structural Bolts, Steel, Heat Treated", "MATERIAL", "MATERIAL", "Legacy bolt designation; verify current adopted specification"),
    Standard("ASTM F3125/F3125M", "High Strength Structural Bolts", "MATERIAL", "MATERIAL", "Structural bolting material"),
    Standard("ASTM A500/A500M", "Cold-Formed Welded and Seamless Carbon Steel Structural Tubing", "MATERIAL", "MATERIAL", "HSS material"),
    Standard("ASTM A106", "Seamless Carbon Steel Pipe for High-Temperature Service", "MATERIAL", "MATERIAL", "Pipe material specification"),
    Standard("CSA S16", "Design of Steel Structures", "STRUCTURAL", "DESIGN", "Canadian steel structures"),
    Standard("JIS B 1186", "Sets of high strength hexagon bolts, hexagon nuts and plain washers", "BOLTING", "MATERIAL", "Japanese structural bolting"),
    Standard("GB 50017", "Standard for design of steel structures", "STRUCTURAL", "DESIGN", "Chinese steel structures"),
    Standard("BS 5950", "Structural use of steelwork in building", "STRUCTURAL", "DESIGN", "Legacy UK steel design; edition/status must be verified"),
    Standard("ABS Rules", "Rules for Building and Classing Offshore Units and Structures", "CLASS", "CLASSIFICATION", "ABS class requirements"),
    Standard("Lloyd's Register Rules", "Rules and Regulations for the Classification of Offshore Units", "CLASS", "CLASSIFICATION", "LR class requirements"),
)

METHODS = ("LRFD", "ASD", "WSD", "LIMIT_STATE", "ALLOWABLE_STRESS", "WORKING_STRESS", "EUROCODE_PARTIAL_FACTORS", "PROJECT_SPECIFIC")



# Provisional starter basis for this fixed-offshore-platform workbench.
# Metadata only: numerical API clauses remain disabled pending licensed clause review.
DEFAULT_OFFSHORE_DESIGN_BASIS = {
    "standard_code": "API RP 2A-LRFD",
    "method": "LRFD",
    "edition": "2nd Edition (2019)",
    "jurisdiction": "Project-defined; confirm Indonesian authority and client requirements",
    "selection_reason": "Load-and-resistance-factor framework selected for the new fixed offshore platform design basis.",
}
SUPPORTING_STEEL_DESIGN_BASIS = {
    "standard_code": "AISC 360",
    "method": "LRFD",
    "edition": "ANSI/AISC 360-22 (2022)",
    "jurisdiction": "Supporting steel reference only; subject to project adoption",
    "selection_reason": "Current AISC specification reference; existing app screening is not verified to this edition.",
}
API_RP_2A_EDITION_REGISTER = {
    "API RP 2A-LRFD": {"method": "LRFD", "edition": "2nd Edition (2019)"},
    "API RP 2A-WSD": {"method": "WSD", "edition": "22nd Edition (2014)"},
}

# Bibliographic status only. Public publisher/catalogue metadata confirms the
# publication and reaffirmation; it does NOT substitute for the licensed text,
# addenda/errata review, or clause-by-clause engineering verification.
API_RP_2A_LRFD_DOCUMENT_CONTROL = {
    "designation": "API RP 2A-LRFD:2019(R2024)",
    "title": "Planning, Designing, and Constructing Fixed Offshore Platforms — Load and Resistance Factor Design",
    "edition": "2nd Edition, August 2019",
    "reaffirmed": "July 2024",
    "publisher": "American Petroleum Institute",
    "scope": "Fixed steel offshore structures including caissons, jackets, monotowers and towers",
    "bibliographic_status": "PUBLIC_METADATA_VERIFIED",
    "licensed_full_text_status": "NOT_PROVIDED_FOR_REVIEW",
    "addenda_errata_review_status": "PENDING_LICENSED_DOCUMENT_REVIEW",
    "clause_verification_status": "NOT_STARTED",
    "numerical_implementation_status": "BLOCKED_NOT_IMPLEMENTED",
    "numerical_code_checks_enabled": False,
    "sources": [
        "https://www.api.org/~/media/files/oil-and-natural-gas/exploration/offshore/improvements-to-offshore-safety-report.pdf",
        "https://shop.standards.ie/en-ie/standards/api-rp-2a-lrfd-2019-r2024--97774_saig_api_api_3452663/",
        "https://store.accuristech.com/products/preview/2079031",
    ],
    "engineering_status": "REVIEW REQUIRED",
}

def list_standards(discipline: str | None = None) -> list[dict]:
    items = _STANDARDS
    if discipline and discipline != "ALL":
        items = tuple(item for item in items if item.discipline == discipline)
    return [asdict(item) for item in items]


def get_default_design_basis() -> dict:
    selected = dict(DEFAULT_OFFSHORE_DESIGN_BASIS)
    resolved = resolve_design_basis(selected["standard_code"], selected["method"],
                                     selected["edition"], selected["jurisdiction"])
    return {**selected, **resolved,
            "document_control": dict(API_RP_2A_LRFD_DOCUMENT_CONTROL),
            "selection_status": "PROVISIONAL_PROJECT_STARTER_BASIS",
            "numerical_code_checks_enabled": False,
            "engineering_status": "REVIEW REQUIRED"}


def get_standard(code: str) -> dict:
    for item in _STANDARDS:
        if item.code == code:
            return asdict(item)
    raise ValueError(f"Unknown standard code: {code}")


def resolve_design_basis(code: str, method: str, edition: str = "", jurisdiction: str = "") -> dict:
    if method not in METHODS:
        raise ValueError(f"Unsupported design method: {method}")
    standard = get_standard(code)
    required_method = {"API RP 2A-LRFD": "LRFD", "API RP 2A-WSD": "WSD"}.get(code)
    if required_method and method != required_method:
        raise ValueError(f"{code} must be paired with the {required_method} design method.")
    registered = API_RP_2A_EDITION_REGISTER.get(code)
    edition_warning = None
    if registered and edition.strip() and edition.strip() != registered["edition"]:
        edition_warning = (
            f"Selected edition {edition.strip()!r} differs from the registered reference "
            f"{registered['edition']!r}; verify contract adoption and amendments."
        )
    return {
        "standard": standard,
        "edition_reference_warning": edition_warning,
        "method": method,
        "edition": edition.strip(),
        "jurisdiction": jurisdiction.strip(),
        "implementation_status": standard["implementation"],
        "numerical_code_checks_enabled": False,
        "calculation_effect": "BASIS_CAPTURE_AND_VALIDATION_GATE_ONLY",
        "warning": (
            "This standard is catalogued but no clause-verified numerical provisions, "
            "load combinations or resistance/allowable-stress factors are connected to "
            "the current screening equations. Results remain preliminary and REVIEW REQUIRED."
        ),
    }
