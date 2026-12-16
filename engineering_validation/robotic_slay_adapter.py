"""Controlled adapters for the preserved Ocean Intella robotic S-lay notebooks.

Only declared input assignments and solve_ivp numerical controls are patched in
an in-memory notebook copy. The original notebook files and governing equation
cells are never modified. The v8b stinger model is blocked because its contact
force is not assembled into the static/dynamic residual in the source notebook.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import time
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = {
    "v8a": REPOSITORY_ROOT / "ocean_intella/robotic_pipe/robotic_pipe_v8a_S_lay.ipynb",
    "v8b": REPOSITORY_ROOT / "ocean_intella/robotic_pipe/robotic_pipe_v8b_S_lay_with_stinger.ipynb",
}
SOURCE_BLOB_SHA = {
    "v8a": "ce43a824ab5096f4bef86be14f7b3ecdf6e76ec0",
    "v8b": "68cce5ff9f1707234804ee3b88e380c90ad69059",
}


class RoboticPipelayAdapterError(ValueError):
    """Input or source-integrity failure in the robotic pipelay adapter."""


class RoboticPipelayExecutionError(RuntimeError):
    """The original notebook could not be executed successfully."""


@dataclass(frozen=True)
class SLayProjectInputs:
    """Explicit SI input contract for the v8a planar dynamic S-lay notebook."""

    segments: int = 12
    submerged_pipe_mass_per_length_kg_m: float = 179.7
    water_depth_m: float = 34.0
    initial_horizontal_tension_N: float = 1_515_000.0
    vessel_mass_kg: float = 39_989_000.0
    hull_length_m: float = 169.0
    vessel_cg_x_m: float = 78.0
    drag_coefficient_links: float = 0.87
    drag_coefficient_end: float = 1.6
    water_density_kg_m3: float = 1025.0
    pipe_outer_diameter_m: float = 0.508
    pipe_wall_thickness_m: float = 0.033
    steel_modulus_Pa: float = 207e9
    duration_s: float = 5.0
    dp_start_s: float = 1.0
    waterplane_area_m2: float = 6000.0
    vessel_restoring_parameter_fip: float = 1e12
    pipe_water_level_control_tension_N: float = 600_000.0
    wave_generalized_force_N: float = -900_000.0
    dp_proportional_gain: float = 2.95e4
    dp_derivative_gain: float = 2.5e4


@dataclass(frozen=True)
class SLaySolverControls:
    """Numerical integration controls; defaults match SciPy solve_ivp defaults."""

    rtol: float = 1e-3
    atol: float = 1e-6
    max_step_s: float | None = None
    timeout_s: int = 3600


def validate_slay_inputs(data: SLayProjectInputs) -> list[str]:
    issues: list[str] = []
    numeric = asdict(data)
    for name, value in numeric.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            issues.append(f"{name} must be a finite numeric value.")
    if issues:
        return issues
    if int(data.segments) != data.segments or data.segments < 6:
        issues.append("segments must be an integer of at least 6.")
    positive = (
        "submerged_pipe_mass_per_length_kg_m", "water_depth_m",
        "initial_horizontal_tension_N", "vessel_mass_kg", "hull_length_m",
        "water_density_kg_m3", "pipe_outer_diameter_m", "pipe_wall_thickness_m",
        "steel_modulus_Pa", "duration_s", "waterplane_area_m2",
    )
    for name in positive:
        if getattr(data, name) <= 0:
            issues.append(f"{name} must be greater than zero.")
    if data.pipe_wall_thickness_m * 2 >= data.pipe_outer_diameter_m:
        issues.append("pipe wall thickness must be less than half the outer diameter.")
    if not 0 <= data.vessel_cg_x_m <= data.hull_length_m:
        issues.append("vessel_cg_x_m must lie between 0 and hull_length_m.")
    if not 0 <= data.dp_start_s <= data.duration_s:
        issues.append("dp_start_s must lie between zero and duration_s.")
    if data.drag_coefficient_links < 0 or data.drag_coefficient_end < 0:
        issues.append("drag coefficients cannot be negative.")
    if data.vessel_restoring_parameter_fip <= 0:
        issues.append("vessel_restoring_parameter_fip must be positive.")
    return issues


def validate_solver_controls(controls: SLaySolverControls) -> list[str]:
    issues = []
    if not math.isfinite(controls.rtol) or controls.rtol <= 0:
        issues.append("rtol must be finite and positive.")
    if not math.isfinite(controls.atol) or controls.atol <= 0:
        issues.append("atol must be finite and positive.")
    if controls.max_step_s is not None and (
        not math.isfinite(controls.max_step_s) or controls.max_step_s <= 0
    ):
        issues.append("max_step_s must be None or finite and positive.")
    if controls.timeout_s < 1:
        issues.append("timeout_s must be positive.")
    return issues


def nonuniform_time_acceleration(time_s: Any, velocity_history: Any) -> tuple[Any, Any]:
    """Return interval-midpoint times and finite-difference acceleration on actual samples."""
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("NumPy is required for nonuniform-time acceleration recovery.") from exc
    t = np.asarray(time_s, dtype=float)
    velocity = np.asarray(velocity_history, dtype=float)
    if t.ndim != 1 or velocity.ndim != 2 or velocity.shape[0] != t.size:
        raise RoboticPipelayAdapterError("time_s must be 1D and velocity_history must have one row per time sample.")
    if t.size < 2 or not np.all(np.isfinite(t)) or not np.all(np.isfinite(velocity)):
        raise RoboticPipelayAdapterError("At least two finite time and velocity samples are required.")
    dt = np.diff(t)
    if np.any(dt <= 0):
        raise RoboticPipelayAdapterError("Solver time samples must be strictly increasing.")
    midpoint_time = 0.5 * (t[:-1] + t[1:])
    acceleration = np.diff(velocity, axis=0) / dt[:, None]
    return midpoint_time, acceleration


def _replace_assignment(cells: list[dict[str, Any]], variable: str, value: str) -> int:
    pattern = re.compile(rf"(?m)^(\s*){re.escape(variable)}\s*=.*$")
    matches = []
    for index, cell in enumerate(cells):
        if cell.get("cell_type") != "code":
            continue
        source = "".join(cell.get("source", []))
        if pattern.search(source):
            matches.append((index, source, pattern))
    if len(matches) != 1:
        raise RoboticPipelayAdapterError(
            f"Expected exactly one source assignment for {variable}; found {len(matches)}."
        )
    index, source, regex = matches[0]
    updated = regex.sub(lambda match: f"{match.group(1)}{variable} = {value}", source, count=1)
    cells[index]["source"] = updated.splitlines(keepends=True)
    return index


def prepare_v8a_notebook(
    inputs: SLayProjectInputs,
    controls: SLaySolverControls = SLaySolverControls(),
) -> dict[str, Any]:
    """Return an in-memory v8a notebook with only input/control substitutions."""
    issues = validate_slay_inputs(inputs) + validate_solver_controls(controls)
    if issues:
        raise RoboticPipelayAdapterError("S-lay preflight failed: " + " ".join(issues))
    path = NOTEBOOKS["v8a"]
    if not path.exists():
        raise RoboticPipelayAdapterError(f"Original v8a notebook is missing: {path}")
    source_bytes = path.read_bytes()
    git_blob_header = f"blob {len(source_bytes)}\0".encode("ascii")
    actual_blob_sha = hashlib.sha1(git_blob_header + source_bytes).hexdigest()
    if actual_blob_sha != SOURCE_BLOB_SHA["v8a"]:
        raise RoboticPipelayAdapterError(
            "Original v8a notebook blob SHA changed; refresh the source audit before execution."
        )
    notebook = json.loads(source_bytes.decode("utf-8"))
    cells = notebook.get("cells", [])
    expected_count = 168
    if len(cells) != expected_count:
        raise RoboticPipelayAdapterError(
            f"v8a source cell count changed: expected {expected_count}, got {len(cells)}."
        )

    values = {
        "N": str(int(inputs.segments)),
        "pipe_weight_per_unit_length": repr(float(inputs.submerged_pipe_mass_per_length_kg_m)),
        "h": repr(float(inputs.water_depth_m)),
        "Fx_0": repr(float(inputs.initial_horizontal_tension_N)),
        "mn": repr(float(inputs.vessel_mass_kg)),
        "L": repr(float(inputs.hull_length_m)),
        "Xg": repr(float(inputs.vessel_cg_x_m)),
        "qw": repr(float(inputs.water_density_kg_m3)),
        "d0": repr(float(inputs.pipe_outer_diameter_m)),
        "dI": repr(float(inputs.pipe_outer_diameter_m - 2 * inputs.pipe_wall_thickness_m)),
        "E": repr(float(inputs.steel_modulus_Pa)),
        "max_t": repr(float(inputs.duration_s)),
        "DP_start": repr(float(inputs.dp_start_s)),
        "Awp": repr(float(inputs.waterplane_area_m2)),
        "fip": repr(float(inputs.vessel_restoring_parameter_fip)),
        "tau_qn": repr(float(inputs.pipe_water_level_control_tension_N)),
        "tau_q_wave": repr(float(inputs.wave_generalized_force_N)),
        "kp": repr(float(inputs.dp_proportional_gain)),
        "kd": repr(float(inputs.dp_derivative_gain)),
    }
    changed_cells: set[int] = set()
    for variable, value in values.items():
        changed_cells.add(_replace_assignment(cells, variable, value))

    cd_cell = next(
        (i for i, c in enumerate(cells)
         if c.get("cell_type") == "code" and "Cd=[0.87 for x in range(N)]" in "".join(c.get("source", []))),
        None,
    )
    if cd_cell is None:
        raise RoboticPipelayAdapterError("Could not locate the inherited Cd assignment cell.")
    cd_source = "".join(cells[cd_cell]["source"])
    cd_source = cd_source.replace(
        "Cd=[0.87 for x in range(N)]",
        f"Cd=[{repr(float(inputs.drag_coefficient_links))} for x in range(N)]",
        1,
    )
    cd_source = cd_source.replace("Cd[-1] = 1.6", f"Cd[-1] = {repr(float(inputs.drag_coefficient_end))}", 1)
    cells[cd_cell]["source"] = cd_source.splitlines(keepends=True)
    changed_cells.add(cd_cell)

    # This is an integrator-control change only; the ODE and all model equations remain intact.
    integration_cell = next(
        (i for i, c in enumerate(cells)
         if c.get("cell_type") == "code" and "us=solve_ivp(dynamic_func, (0,max_t),q0, args=(q,))" in "".join(c.get("source", []))),
        None,
    )
    if integration_cell is None:
        raise RoboticPipelayAdapterError("Could not locate the original solve_ivp call.")
    if controls.rtol != 1e-3 or controls.atol != 1e-6 or controls.max_step_s is not None:
        src = "".join(cells[integration_cell]["source"])
        old = "us=solve_ivp(dynamic_func, (0,max_t),q0, args=(q,))"
        kwargs = f"rtol={controls.rtol!r}, atol={controls.atol!r}"
        if controls.max_step_s is not None:
            kwargs += f", max_step={controls.max_step_s!r}"
        new = f"us=solve_ivp(dynamic_func, (0,max_t),q0, args=(q,), {kwargs})"
        src = src.replace(old, new, 1)
        cells[integration_cell]["source"] = src.splitlines(keepends=True)
        changed_cells.add(integration_cell)

    # Correct legacy post-processing: solve_ivp returns adaptive, nonuniform us.t.
    # Acceleration is interval-based and is therefore paired with interval midpoints.
    postprocess_replacements = {
        141: ("dt=max_t/us_.shape[0]", "dt = np.diff(t_)\nt_force_ = 0.5 * (t_[:-1] + t_[1:])\nif np.any(dt <= 0):\n    raise ValueError('solve_ivp time samples must be strictly increasing')"),
        142: ("(velocities_1.reshape(len(velocities_1),len(q),1)\n                                  - velocities_0.reshape(len(velocities_0),len(q),1))/dt", "(velocities_1.reshape(len(velocities_1),len(q),1)\n                                  - velocities_0.reshape(len(velocities_0),len(q),1))/dt[:, None, None]"),
        146: ("plt.plot(t_[:len(tmp__)],tmp__[:,0],'-')", "plt.plot(t_force_[:len(tmp__)],tmp__[:,0],'-')"),
        147: ("plt.plot(t_[:len(tmp__)],tmp__[:,1],'-')", "plt.plot(t_force_[:len(tmp__)],tmp__[:,1],'-')"),
        149: ("indices = np.where((t_ > 3.5) & (t_<4.0))", "indices = np.where((t_force_ > 3.5) & (t_force_<4.0))"),
    }
    for cell_index, (old_source, new_source) in postprocess_replacements.items():
        if cell_index >= len(cells) or cells[cell_index].get("cell_type") != "code":
            raise RoboticPipelayAdapterError(f"Expected v8a post-processing code cell {cell_index} is missing.")
        cell_source = "".join(cells[cell_index].get("source", []))
        if old_source not in cell_source:
            raise RoboticPipelayAdapterError(
                f"v8a post-processing cell {cell_index} no longer matches the audited source; refresh audit."
            )
        cell_source = cell_source.replace(old_source, new_source, 1)
        cells[cell_index]["source"] = cell_source.splitlines(keepends=True)
        changed_cells.add(cell_index)

    # scipy.misc.derivative is imported but not used by this notebook; remove only
    # this obsolete import from the in-memory copy for modern SciPy compatibility.
    import_cell = next(
        (i for i, c in enumerate(cells)
         if c.get("cell_type") == "code" and "from scipy.misc import derivative" in "".join(c.get("source", []))),
        None,
    )
    if import_cell is not None:
        src = "".join(cells[import_cell]["source"])
        src = src.replace("from scipy.misc import derivative\n", "")
        cells[import_cell]["source"] = src.splitlines(keepends=True)
        changed_cells.add(import_cell)

    notebook["_ocean_intella_adapter"] = {
        "variant": "v8a",
        "source_path": str(path.relative_to(REPOSITORY_ROOT)),
        "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source_blob_sha": actual_blob_sha,
        "compatibility_shim": "Removed unused scipy.misc.derivative import from in-memory copy only.",
        "changed_cell_indexes": sorted(changed_cells),
        "governing_equation_cells_modified": False,
        "inputs": asdict(inputs),
        "solver_controls": asdict(controls),
    }
    return notebook



def catenary_profile_reference(
    inputs: SLayProjectInputs,
    segments: int | None = None,
) -> dict[str, Any]:
    """Analytical initial catenary/profile mesh reference from the notebook equations.

    This is a geometry-only regression reference. It does not execute or validate
    the dynamic equations of motion.
    """
    issues = validate_slay_inputs(inputs)
    if issues:
        raise RoboticPipelayAdapterError("Catenary preflight failed: " + " ".join(issues))
    n = int(segments if segments is not None else inputs.segments)
    if n < 2:
        raise RoboticPipelayAdapterError("Catenary reference requires at least two segments.")
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError("NumPy is required for catenary profile reference generation.") from exc

    w = inputs.submerged_pipe_mass_per_length_kg_m * 9.81
    horizontal_tension = inputs.initial_horizontal_tension_N
    a = horizontal_tension / w
    ltd = a * np.arccosh(1.0 + inputs.water_depth_m / a)
    x = np.linspace(0.0, ltd, n + 1)
    z = a * (np.cosh(x / a) - 1.0)
    arc = a * np.sinh(x / a)
    chord = np.sqrt(np.diff(x) ** 2 + np.diff(z) ** 2)
    midpoint_x = 0.5 * (x[:-1] + x[1:])
    exact_midpoint_z = a * (np.cosh(midpoint_x / a) - 1.0)
    chord_midpoint_z = 0.5 * (z[:-1] + z[1:])
    deviation = np.abs(exact_midpoint_z - chord_midpoint_z)
    return {
        "segments": n,
        "horizontal_touchdown_distance_m": float(ltd),
        "depth_at_vessel_m": float(z[-1]),
        "suspended_arc_length_m": float(arc[-1]),
        "minimum_chord_length_m": float(np.min(chord)),
        "maximum_chord_length_m": float(np.max(chord)),
        "maximum_midpoint_chord_deviation_m": float(np.max(deviation)),
        "x_m": x.tolist(),
        "z_m": z.tolist(),
        "arc_length_coordinate_m": arc.tolist(),
        "assessment_status": "GEOMETRY_REFERENCE_ONLY_REVIEW_REQUIRED",
    }

def prepare_v8b_notebook(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
    """Block v8b execution until stinger contact is assembled into the residual."""
    raise RoboticPipelayAdapterError(
        "v8b execution blocked: stinger_state/tau_stinger are defined but "
        "tau_stinger is not assembled into static_func or dynamic_func. "
        "Do not treat this notebook as a coupled stinger solver."
    )


def _nbclient_compatible_notebook_dict(prepared: dict[str, Any]) -> dict[str, Any]:
    """Convert JSON notebook cell source arrays to nbformat's required strings."""
    notebook_data = {key: value for key, value in prepared.items() if not key.startswith("_ocean_intella")}
    notebook_data["cells"] = []
    for cell in prepared.get("cells", []):
        normalized = dict(cell)
        source = normalized.get("source", "")
        if isinstance(source, list):
            normalized["source"] = "".join(source)
        notebook_data["cells"].append(normalized)
    return notebook_data


def run_v8a_original_notebook(
    inputs: SLayProjectInputs,
    controls: SLaySolverControls = SLaySolverControls(),
    project_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute an in-memory parameterized copy of the original v8a notebook.

    This is an opt-in, long-running research execution. The source notebook is
    not modified. Saved baseline execution took about 26 minutes for N=12.
    """
    prepared = prepare_v8a_notebook(inputs, controls)
    try:
        import nbformat
        from nbclient import NotebookClient
    except ImportError as exc:
        raise RoboticPipelayExecutionError(
            "Notebook execution dependencies are missing. Install nbclient, "
            "nbformat, ipykernel, scipy, numdifftools and matplotlib."
        ) from exc

    export_source = r'''
import json as _oi_json
import numpy as _oi_np
_q_hist = _oi_np.asarray(us.y[:N, :].T, dtype=float)
_alpha_hist = _oi_np.cumsum(_q_hist, axis=1)
_l_arr = _oi_np.asarray(l, dtype=float)
_x_vessel = _oi_np.sum(_l_arr[None, :] * _oi_np.cos(_alpha_hist), axis=1)
_y_vessel = _oi_np.sum(_l_arr[None, :] * _oi_np.sin(_alpha_hist), axis=1)
_oi_result = {
    "solver_success": bool(us.success),
    "solver_message": str(us.message),
    "function_evaluations": int(us.nfev),
    "time_s": _oi_np.asarray(us.t, dtype=float).tolist(),
    "vessel_x_m": _x_vessel.tolist(),
    "vessel_y_m": _y_vessel.tolist(),
    "initial_profile_x_m": _oi_np.asarray(x0, dtype=float).tolist(),
    "initial_profile_z_m": _oi_np.asarray(y0, dtype=float).tolist(),
    "initial_profile_arc_length_m": _oi_np.asarray(s0, dtype=float).tolist(),
    "state_shape": list(us.y.shape),
    "top_force_recovery_horizontal_N": _oi_np.asarray(tmp__[:, 0], dtype=float).tolist(),
    "top_force_recovery_vertical_N": _oi_np.asarray(tmp__[:, 1], dtype=float).tolist(),
    "top_force_recovery_peak_horizontal_N": float(_oi_np.max(tmp__[:, 0])),
    "top_force_recovery_selected_interval_peak_horizontal_N": float(_oi_np.max(tmp__[indices[0], 0])) if len(indices[0]) else None,
    "top_force_recovery_selected_interval_start_s": 3.5,
    "top_force_recovery_selected_interval_end_s": 4.0,
    "top_force_recovery_time_s": _oi_np.asarray(t_force_[:len(tmp__)], dtype=float).tolist(),
    "max_abs_bending_strain_snapshot": float(eps_bending_max),
    "mesh_segments": int(N),
}
print("OCEAN_INTELLA_RESULT:" + _oi_json.dumps(_oi_result, allow_nan=False))
'''
    notebook = nbformat.from_dict(_nbclient_compatible_notebook_dict(prepared))
    notebook.cells.append(nbformat.v4.new_code_cell(export_source))
    start = time.perf_counter()
    try:
        client = NotebookClient(
            notebook,
            timeout=int(controls.timeout_s),
            kernel_name="python3",
            allow_errors=False,
            resources={"metadata": {"path": str(REPOSITORY_ROOT)}},
        )
        executed = client.execute()
    except Exception as exc:
        raise RoboticPipelayExecutionError(
            f"Original v8a notebook execution failed or timed out: {type(exc).__name__}: {exc}"
        ) from exc

    marker = "OCEAN_INTELLA_RESULT:"
    payload = None
    for output in executed.cells[-1].get("outputs", []):
        if output.get("output_type") == "stream":
            for line in output.get("text", "").splitlines():
                if line.startswith(marker):
                    payload = json.loads(line[len(marker):])
    if payload is None:
        raise RoboticPipelayExecutionError("Notebook completed but did not emit the expected result payload.")

    project_context = project_context or {}
    run_identity = {
        "source_sha256": prepared["_ocean_intella_adapter"]["source_sha256"],
        "inputs": asdict(inputs),
        "solver_controls": asdict(controls),
        "project_context": project_context,
    }
    run_id = hashlib.sha256(json.dumps(run_identity, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    payload.update({
        "run_id": run_id,
        "project_context": project_context,
        "assessment_status": "REVIEW_REQUIRED",
        "solver_variant": "S-lay v8a",
        "source_path": prepared["_ocean_intella_adapter"]["source_path"],
        "source_sha256": prepared["_ocean_intella_adapter"]["source_sha256"],
        "source_blob_sha": prepared["_ocean_intella_adapter"]["source_blob_sha"],
        "inputs": asdict(inputs),
        "solver_controls": asdict(controls),
        "execution_runtime_s": time.perf_counter() - start,
        "governing_equation_cells_modified": False,
        "dynamic_force_recovery_warning": (
            "Acceleration recovery now uses diff(us.t) and interval-midpoint times. "
            "This corrects time discretization only; the inherited force reconstruction "
            "and physical model still require independent validation."
        ),
        "dynamic_force_recovery_method": "FINITE_DIFFERENCE_ACTUAL_SOLVER_TIME_INTERVALS",
    })
    return payload


def run_v8a_sensitivity_study(
    base_inputs: SLayProjectInputs,
    segment_counts: tuple[int, ...] = (12, 24, 42),
    max_step_values_s: tuple[float | None, ...] = (None, 0.05),
    rtol: float = 1e-3,
    atol: float = 1e-6,
    timeout_s: int = 3600,
) -> dict[str, Any]:
    """Run explicit v8a mesh/time-control cases; expensive and opt-in."""
    cases = []
    for segments in segment_counts:
        for max_step in max_step_values_s:
            case_inputs = SLayProjectInputs(**{**asdict(base_inputs), "segments": segments})
            controls = SLaySolverControls(rtol=rtol, atol=atol, max_step_s=max_step, timeout_s=timeout_s)
            result = run_v8a_original_notebook(case_inputs, controls)
            cases.append({
                "segments": segments,
                "max_step_s": max_step,
                "solver_success": result["solver_success"],
                "runtime_s": result["execution_runtime_s"],
                "state_shape": result["state_shape"],
                "top_force_horizontal_peak_N": result["top_force_recovery_selected_interval_peak_horizontal_N"],
                "top_force_metric_status": "CORRECTED_ACTUAL_TIME_POSTPROCESSING_REVIEW_REQUIRED",
                "assessment_status": "REVIEW_REQUIRED",
                "source_sha256": result["source_sha256"],
            })
    return {
        "study_type": "v8a mesh and adaptive integration control sensitivity",
        "cases": cases,
        "assessment_status": "REVIEW_REQUIRED",
        "note": "This study changes only mesh input and solve_ivp controls, not governing equations.",
        "dynamic_top_force_warning": "Top-force acceleration recovery now uses actual solve_ivp time intervals. This is a numerical post-processing correction, not independent physical validation."
    }
