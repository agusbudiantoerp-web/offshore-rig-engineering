"""Long-running, artifact-producing S-lay v8a validation entry point.

Run only in a controlled runner with sufficient wall-clock allowance. The
original notebook is executed in memory through the reviewed adapter.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path
import platform
import sys
import time

from engineering_validation.robotic_slay_adapter import (
    SLayProjectInputs,
    SLaySolverControls,
    run_v8a_original_notebook,
)
from engineering_validation.pipelay_report import build_slay_dynamic_report_pdf


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--segments", type=int, default=12)
    parser.add_argument("--duration-s", type=float, default=5.0)
    parser.add_argument("--rtol", type=float, default=1e-3)
    parser.add_argument("--atol", type=float, default=1e-6)
    parser.add_argument("--max-step-s", type=float, default=None)
    parser.add_argument("--timeout-s", type=int, default=21_000)
    parser.add_argument("--output-dir", type=Path, default=Path("robotic-slay-validation-output"))
    parser.add_argument("--label", default="manual")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    inputs = SLayProjectInputs(segments=args.segments, duration_s=args.duration_s)
    controls = SLaySolverControls(
        rtol=args.rtol,
        atol=args.atol,
        max_step_s=args.max_step_s,
        timeout_s=args.timeout_s,
    )
    started = time.perf_counter()
    result = run_v8a_original_notebook(
        inputs,
        controls,
        project_context={
            "project_name": "S-lay controlled validation fixture",
            "project_code": "SLAY-VALIDATION",
            "project_revision": "A",
            "project_phase": "Engineering validation",
            "engineering_domains": ["Offshore Installation Engineering"],
            "design_basis_references": {"design_basis": "Legacy notebook reference fixture"},
            "input_maturity": "Research fixture; not project-approved",
        },
    )
    result["validation_label"] = args.label
    result["runner_environment"] = {
        "python": sys.version,
        "platform": platform.platform(),
        "wall_clock_runtime_s": time.perf_counter() - started,
    }
    result["assessment_status"] = "REVIEW_REQUIRED"
    result["reproduction_status"] = "EXECUTED_NOT_YET_INDEPENDENTLY_ACCEPTED"
    result["sensitivity_case"] = {
        "segments": args.segments,
        "duration_s": args.duration_s,
        "rtol": args.rtol,
        "atol": args.atol,
        "max_step_s": args.max_step_s,
        "timeout_s": args.timeout_s,
    }

    json_path = args.output_dir / "result.json"
    json_path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    pdf_path = args.output_dir / "calculation-report.pdf"
    pdf_path.write_bytes(build_slay_dynamic_report_pdf(result))

    time_s = result.get("time_s", [])
    vessel_x = result.get("vessel_x_m", [])
    vessel_y = result.get("vessel_y_m", [])
    force_t = result.get("top_force_recovery_time_s", [])
    force_x = result.get("top_force_recovery_horizontal_N", [])
    force_z = result.get("top_force_recovery_vertical_N", [])
    row_count = max(len(time_s), len(force_t))
    csv_path = args.output_dir / "response-history.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "state_time_s", "vessel_x_m", "vessel_y_m",
            "top_force_interval_midpoint_s", "top_force_horizontal_N", "top_force_vertical_N",
        ])
        writer.writeheader()
        for index in range(row_count):
            writer.writerow({
                "state_time_s": time_s[index] if index < len(time_s) else "",
                "vessel_x_m": vessel_x[index] if index < len(vessel_x) else "",
                "vessel_y_m": vessel_y[index] if index < len(vessel_y) else "",
                "top_force_interval_midpoint_s": force_t[index] if index < len(force_t) else "",
                "top_force_horizontal_N": force_x[index] if index < len(force_x) else "",
                "top_force_vertical_N": force_z[index] if index < len(force_z) else "",
            })

    manifest = {
        "record_type": "robotic_slay_long_run_artifact_manifest",
        "assessment_status": "REVIEW_REQUIRED",
        "reproduction_status": result["reproduction_status"],
        "run_id": result["run_id"],
        "source_blob_sha": result["source_blob_sha"],
        "source_sha256": result["source_sha256"],
        "inputs": asdict(inputs),
        "solver_controls": asdict(controls),
        "solver_success": result["solver_success"],
        "function_evaluations": result["function_evaluations"],
        "runtime_s": result["execution_runtime_s"],
        "state_shape": result["state_shape"],
        "top_force_recovery_method": result["dynamic_force_recovery_method"],
        "selected_interval_peak_horizontal_N": result["top_force_recovery_selected_interval_peak_horizontal_N"],
        "files": [json_path.name, pdf_path.name, csv_path.name],
    }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2, allow_nan=False))
    return 0 if result["solver_success"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
