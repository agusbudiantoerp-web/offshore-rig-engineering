"""Project-scoped DEAP adapter for the preserved static pipelay solver.

The legacy static_pipelay.py equations are called unchanged through the
validated adapter. The original hard-coded GA script is preserved as a source
artifact; this module makes its variables, objective, constraints and run
configuration explicit and auditable for project use.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import random
from pathlib import Path
from typing import Any, Callable

from .pipelay_guardrails import StaticPipelayInputs, ValidationError
from .static_pipelay_adapter import run_validated_static_pipelay


PARAMETER_NAMES = (
    "thetaPT", "LFL", "RB", "ELPT", "LPT", "ELWL", "LMP", "RS", "CL"
)
PARAMETER_UNITS = {
    "thetaPT": "deg", "LFL": "m", "RB": "m", "ELPT": "m",
    "LPT": "m", "ELWL": "m", "LMP": "m", "RS": "m", "CL": "m",
}
LEGACY_BOUNDS_LOW = (0.0, 80.0, 100.0, 5.0, 5.0, 3.0, 2.0, 100.0, 40.0)
LEGACY_BOUNDS_HIGH = (5.0, 150.0, 250.0, 15.0, 20.0, 20.0, 10.0, 250.0, 80.0)


@dataclass(frozen=True)
class PipelayGAProjectInputs:
    project_id: str
    project_revision: str = ""
    client: str = ""
    facility_type: str = ""
    project_phase: str = ""
    engineering_domains: str = ""
    design_basis_reference: str = ""
    metocean_reference: str = ""
    input_maturity: str = ""
    ODs: float = 323.9
    ts: float = 14.2
    Es: float = 207.0
    SMYS: float = 358.0
    rho_s: float = 7850.0
    tFBE: float = 0.5
    rhoFBE: float = 1300.0
    tconc: float = 50.0
    rho_conc: float = 2250.0
    d: float = 50.0
    rho_sea: float = 1025.0
    mu_roller: float = 0.1

    def to_solver_inputs(self, variables: dict[str, float]) -> StaticPipelayInputs:
        return StaticPipelayInputs(
            ODs=self.ODs, ts=self.ts, Es=self.Es, SMYS=self.SMYS,
            rho_s=self.rho_s, tFBE=self.tFBE, rhoFBE=self.rhoFBE,
            tconc=self.tconc, rho_conc=self.rho_conc, d=self.d,
            rho_sea=self.rho_sea, mu_roller=self.mu_roller,
            **{name: float(variables[name]) for name in PARAMETER_NAMES},
        )


@dataclass(frozen=True)
class PipelayGAConstraints:
    touchdown_stress_ratio_min: float = 0.30
    touchdown_stress_ratio_max: float = 0.60
    barge_stress_ratio_max: float = 0.90
    penalty_multiplier: float = 10.0
    invalid_result_fitness: float = 1.0e12


@dataclass(frozen=True)
class PipelayGABounds:
    low: tuple[float, ...] = LEGACY_BOUNDS_LOW
    high: tuple[float, ...] = LEGACY_BOUNDS_HIGH


@dataclass(frozen=True)
class PipelayGAConfig:
    population_size: int = 250
    generations: int = 50
    crossover_probability: float = 0.90
    mutation_probability: float = 0.50
    tournament_size: int = 2
    hall_of_fame_size: int = 5
    crowding_factor: float = 20.0
    random_seed: int = 42


def _validate_project(project: PipelayGAProjectInputs) -> list[str]:
    issues = []
    if not project.project_id.strip():
        issues.append("project_id is required for traceable optimization.")
    metadata_fields = {
        "project_id", "project_revision", "client", "facility_type",
        "project_phase", "engineering_domains", "design_basis_reference",
        "metocean_reference", "input_maturity",
    }
    for name, value in asdict(project).items():
        if name in metadata_fields:
            continue
        if not math.isfinite(float(value)):
            issues.append(f"{name} must be finite.")
    if project.ODs <= 0 or project.ts <= 0 or project.ts * 2 >= project.ODs:
        issues.append("Pipe OD/wall thickness must satisfy ODs > 2*ts > 0 (mm).")
    if project.Es <= 0 or project.SMYS <= 0 or project.rho_s <= 0 or project.rho_sea <= 0:
        issues.append("Steel modulus, SMYS and densities must be positive.")
    if min(project.tFBE, project.tconc, project.mu_roller) < 0:
        issues.append("Coating thickness and roller friction cannot be negative.")
    if project.tFBE > 0 and project.rhoFBE <= 0:
        issues.append("FBE density must be positive when FBE thickness is non-zero.")
    if project.tconc > 0 and project.rho_conc <= 0:
        issues.append("Concrete density must be positive when concrete thickness is non-zero.")
    if project.d <= 0:
        issues.append("Water depth must be positive.")
    return issues


def _validate_bounds(bounds: PipelayGABounds) -> list[str]:
    if len(bounds.low) != len(PARAMETER_NAMES) or len(bounds.high) != len(PARAMETER_NAMES):
        return ["GA bounds must contain exactly nine low/high values."]
    issues = []
    for name, low, high in zip(PARAMETER_NAMES, bounds.low, bounds.high):
        if not math.isfinite(float(low)) or not math.isfinite(float(high)) or low >= high:
            issues.append(f"Invalid search bounds for {name}.")
    return issues


def _validate_config(config: PipelayGAConfig) -> list[str]:
    issues = []
    if config.population_size < 4:
        issues.append("population_size must be at least 4.")
    if config.generations < 1:
        issues.append("generations must be at least 1.")
    if config.population_size * (config.generations + 1) > 100_000:
        issues.append("Requested GA exceeds the 100,000-evaluation safety limit; reduce population or generations.")
    if not all(math.isfinite(float(value)) for value in (
        config.crossover_probability, config.mutation_probability, config.crowding_factor
    )):
        issues.append("GA probabilities and crowding_factor must be finite.")
    if not 0 <= config.crossover_probability <= 1:
        issues.append("crossover_probability must be between 0 and 1.")
    if not 0 <= config.mutation_probability <= 1:
        issues.append("mutation_probability must be between 0 and 1.")
    if config.tournament_size < 2:
        issues.append("tournament_size must be at least 2.")
    if config.hall_of_fame_size < 1 or config.hall_of_fame_size >= config.population_size:
        issues.append("hall_of_fame_size must be positive and smaller than population_size.")
    if config.crowding_factor <= 0:
        issues.append("crowding_factor must be positive.")
    return issues


def _fitness_from_result(
    result: dict[str, Any],
    constraints: PipelayGAConstraints,
) -> tuple[float, bool]:
    tension = float(result["top_tension_kN"])
    touchdown = float(result["touchdown_stress_ratio"])
    barge = float(result["barge_steel_stress_ratio"])
    feasible_under_legacy_screen = (
        constraints.touchdown_stress_ratio_min <= touchdown <= constraints.touchdown_stress_ratio_max
        and barge <= constraints.barge_stress_ratio_max
    )
    return (
        tension if feasible_under_legacy_screen else tension * constraints.penalty_multiplier,
        feasible_under_legacy_screen,
    )


def _git_blob_sha_candidates(path: Path) -> set[str]:
    raw = path.read_bytes()
    normalized_lf = raw.replace(b"\r\n", b"\n")
    variants = {raw, normalized_lf, normalized_lf.replace(b"\n", b"\r\n")}
    digests = set()
    for content in variants:
        header = f"blob {len(content)}\0".encode("ascii")
        digests.add(hashlib.sha1(header + content).hexdigest())
    return digests

def _verify_legacy_source_files() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    sources = {
        "static_solver_git_blob_sha": (
            root / "ocean_intella/pipelay_profile_optimization/static_pipelay.py",
            "ce2886dd38c1ab849a95325e0adb3f29cf2c6968",
        ),
        "legacy_ga_git_blob_sha": (
            root / "ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py",
            "a36b70bb1963bf6fc2faed99115225dbe568f950",
        ),
        "elitism_helper_git_blob_sha": (
            root / "ocean_intella/pipelay_profile_optimization/elitism.py",
            "b47dd443ae5cad9ab2d656550fb8e0bc4d8f8e95",
        ),
    }
    actual = {}
    for key, (path, expected) in sources.items():
        if not path.exists():
            raise ValidationError(f"Required preserved solver source is missing: {path}.")
        digests = _git_blob_sha_candidates(path)
        if expected not in digests:
            raise ValidationError(
                f"Preserved solver source changed ({path.name}); expected Git blob {expected}, "
                f"available checkout hashes are {sorted(digests)}. Refresh source audit before GA execution."
            )
        actual[key] = expected
    return actual


def run_project_pipelay_ga(
    project: PipelayGAProjectInputs,
    bounds: PipelayGABounds = PipelayGABounds(),
    config: PipelayGAConfig = PipelayGAConfig(),
    constraints: PipelayGAConstraints = PipelayGAConstraints(),
    solver: Callable[..., tuple[float, float, float]] | None = None,
) -> dict[str, Any]:
    """Run DEAP elitist GA against the unchanged legacy static solver."""
    issues = _validate_project(project) + _validate_bounds(bounds) + _validate_config(config)
    if issues:
        raise ValidationError("Pipelay GA preflight failed: " + " ".join(issues))
    source_hashes = _verify_legacy_source_files()
    constraint_values = (
        constraints.touchdown_stress_ratio_min,
        constraints.touchdown_stress_ratio_max,
        constraints.barge_stress_ratio_max,
        constraints.penalty_multiplier,
        constraints.invalid_result_fitness,
    )
    if not all(math.isfinite(float(value)) for value in constraint_values):
        raise ValidationError("GA constraint values must be finite.")
    if (
        constraints.touchdown_stress_ratio_min < 0
        or constraints.touchdown_stress_ratio_min >= constraints.touchdown_stress_ratio_max
        or constraints.barge_stress_ratio_max <= 0
        or constraints.penalty_multiplier <= 1
        or constraints.invalid_result_fitness <= 0
    ):
        raise ValidationError("GA penalty or stress-ratio constraint settings are invalid.")

    try:
        from deap import base, creator, tools
        from ocean_intella.pipelay_profile_optimization.elitism import eaSimpleWithElitism
    except ImportError as exc:
        raise RuntimeError("Install the DEAP dependency and run from the repository root.") from exc

    fitness_name = "OceanIntellaPipelayFitnessMin"
    individual_name = "OceanIntellaPipelayIndividual"
    if not hasattr(creator, fitness_name):
        creator.create(fitness_name, base.Fitness, weights=(-1.0,))
    if not hasattr(creator, individual_name):
        creator.create(individual_name, list, fitness=getattr(creator, fitness_name))

    toolbox = base.Toolbox()
    for i, (low, high) in enumerate(zip(bounds.low, bounds.high)):
        toolbox.register(f"attribute_{i}", random.uniform, float(low), float(high))
    attributes = tuple(getattr(toolbox, f"attribute_{i}") for i in range(len(PARAMETER_NAMES)))
    toolbox.register("individual", tools.initCycle, getattr(creator, individual_name), attributes, n=1)
    toolbox.register("population", tools.initRepeat, list, toolbox.individual)

    evaluation_records: dict[tuple[float, ...], dict[str, Any]] = {}
    evaluation_count = 0

    def evaluate(individual):
        nonlocal evaluation_count
        evaluation_count += 1
        variables = {name: float(value) for name, value in zip(PARAMETER_NAMES, individual)}
        key = tuple(round(variables[name], 10) for name in PARAMETER_NAMES)
        try:
            output = run_validated_static_pipelay(project.to_solver_inputs(variables), solver=solver)
            fitness, feasible = _fitness_from_result(output, constraints)
            evaluation_records[key] = {
                "variables": variables,
                "solver_output": output,
                "fitness_kN": fitness,
                "feasible_under_legacy_screen": feasible,
                "preflight_status": "INPUT_CHECKS_PASSED_ONLY",
            }
            return (float(fitness),)
        except (ValidationError, ValueError, ArithmeticError, RuntimeError) as exc:
            evaluation_records[key] = {
                "variables": variables,
                "error": f"{type(exc).__name__}: {exc}",
                "fitness_kN": float(constraints.invalid_result_fitness),
                "feasible_under_legacy_screen": False,
                "preflight_status": "REJECTED_OR_SOLVER_ERROR",
            }
            return (float(constraints.invalid_result_fitness),)

    toolbox.register("evaluate", evaluate)
    toolbox.register("select", tools.selTournament, tournsize=config.tournament_size)
    toolbox.register(
        "mate", tools.cxSimulatedBinaryBounded,
        low=list(bounds.low), up=list(bounds.high), eta=config.crowding_factor,
    )
    toolbox.register(
        "mutate", tools.mutPolynomialBounded,
        low=list(bounds.low), up=list(bounds.high), eta=config.crowding_factor,
        indpb=1.0 / len(PARAMETER_NAMES),
    )

    stats = tools.Statistics(lambda individual: individual.fitness.values[0])
    stats.register("min", min)
    stats.register("avg", lambda values: sum(values) / len(values))
    hall_of_fame = tools.HallOfFame(config.hall_of_fame_size)

    previous_random_state = random.getstate()
    try:
        random.seed(config.random_seed)
        population = toolbox.population(n=config.population_size)
        population, logbook = eaSimpleWithElitism(
            population, toolbox,
            cxpb=config.crossover_probability,
            mutpb=config.mutation_probability,
            ngen=config.generations,
            stats=stats,
            halloffame=hall_of_fame,
            verbose=False,
        )
    finally:
        random.setstate(previous_random_state)

    if not hall_of_fame.items:
        raise RuntimeError("GA completed without a hall-of-fame candidate.")
    best = hall_of_fame.items[0]
    best_key = tuple(round(float(value), 10) for value in best)
    best_record = evaluation_records.get(best_key)
    if best_record is None:
        raise RuntimeError("Best GA individual has no matching solver evaluation record.")

    source_manifest = {
        "static_solver": "ocean_intella/pipelay_profile_optimization/static_pipelay.py",
        "static_solver_git_blob_sha": source_hashes["static_solver_git_blob_sha"],
        "legacy_ga_source": "ocean_intella/pipelay_profile_optimization/pipelay_profile_ga_optimization.py",
        "legacy_ga_git_blob_sha": source_hashes["legacy_ga_git_blob_sha"],
        "elitism_helper": "ocean_intella/pipelay_profile_optimization/elitism.py",
        "elitism_helper_git_blob_sha": source_hashes["elitism_helper_git_blob_sha"],
        "objective": "minimize top tension in kN",
        "constraints": asdict(constraints),
        "legacy_ga_settings": {
            "population_size": 250, "generations": 50,
            "crossover_probability": 0.9, "mutation_probability": 0.5,
            "tournament_size": 2, "hall_of_fame_size": 5,
            "crowding_factor": 20.0, "random_seed": 42,
        },
        "legacy_equations_modified": False,
    }
    identity = {
        "project": asdict(project), "bounds": asdict(bounds),
        "config": asdict(config), "constraints": asdict(constraints),
        "source_manifest": source_manifest,
    }
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    history = [
        {"generation": int(record["gen"]), "evaluations": int(record["nevals"]),
         "best_fitness_kN": float(record["min"]), "mean_fitness_kN": float(record["avg"])}
        for record in logbook
    ]
    return {
        "schema_version": "1.0",
        "record_type": "project_pipelay_ga_calculation_record",
        "run_id": run_id,
        "project": asdict(project),
        "search_parameters": [
            {"name": name, "unit": PARAMETER_UNITS[name],
             "lower_bound": float(low), "upper_bound": float(high),
             "best_value": float(value)}
            for name, low, high, value in zip(PARAMETER_NAMES, bounds.low, bounds.high, best)
        ],
        "objective": {
            "name": "minimum legacy static solver top tension",
            "unit": "kN",
            "best_fitness_kN": float(best.fitness.values[0]),
            "best_top_tension_kN": (
                float(best_record["solver_output"]["top_tension_kN"])
                if "solver_output" in best_record else None
            ),
        },
        "constraints": asdict(constraints),
        "best_candidate": best_record,
        "optimizer": asdict(config),
        "generation_history": history,
        "evaluation_count": evaluation_count,
        "source_manifest": source_manifest,
        "assessment_status": "REVIEW_REQUIRED",
        "limitations": [
            "Uses the unchanged inherited static_pipelay.py equations through the validated adapter.",
            "Legacy stress-ratio limits are screening constraints, not code acceptance criteria.",
            "A feasible GA candidate is not a design approval or proof of physical validity.",
            "Direction-of-travel/friction applicability remains unresolved in the legacy static solver.",
        ],
    }
