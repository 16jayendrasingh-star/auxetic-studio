"""Deterministic width sensitivity, independent of the search surrogate."""

import csv
import io
import json
from dataclasses import replace

from .geometry import Cell, sheet
from .inputs import TOLERANCES
from .search import COARSE, FINE, refinement_check, solve_shape, within_limit
from .study_cache import StudyCache


def assess(row, report):
    if not row.get("converged"):
        return "Unresolved"
    fails = []
    if row["width_mm"] < report["minimum"]:
        fails.append("Width")
    if row["stiffness"] < report["floor"]:
        fails.append("Stiffness")
    target = report["target"]
    if report["method"] == "NSGA-II":
        passed = row["ratio"] <= target and row["ratio"] < 0
    else:
        passed = within_limit(abs(row["ratio"] - target), 0.05)
    if not passed:
        fails.append("Ratio")
    return " + ".join(fails) or "Pass"


def study(report, microns):
    if type(microns) is not int or microns not in TOLERANCES:
        raise ValueError("Unsupported tolerance")
    nominal = Cell(**report["best"]["cell"])
    rows = []
    for i in range(-2, 3):
        offset = i * microns / 2000
        cell = replace(nominal, width=round(nominal.width + offset, 9))
        row = {"offset_mm": offset, "width_mm": cell.width}
        try:
            shape = sheet(cell, 0.6, as_built=True)
            coarse = solve_shape(cell, shape, COARSE)
            fine = solve_shape(cell, shape, FINE)
            refinement_check(coarse, fine, report["target"])
            row["initial_ratio"] = fine["ratio"]
            row["initial_stiffness"] = fine["stiffness"]
            if not fine["converged"]:
                fine = refinement_check(
                    fine, solve_shape(cell, shape, 0.3), report["target"]
                )
            row["mesh_mm"] = fine["mesh_size"]
            row.update(
                {
                    key: fine[key]
                    for key in (
                        "ratio",
                        "stiffness",
                        "ratio_change",
                        "stiffness_change",
                        "converged",
                        "imbalance",
                    )
                }
            )
            row["volume_mm3"] = fine["area_mm2"] * report["depth_mm"]
            row["coarse_ratio"] = coarse["ratio"]
            row["coarse_stiffness"] = coarse["stiffness"]
        except (ValueError, RuntimeError):
            row["converged"] = False
        row["status"] = assess(row, report)
        rows.append(row)
    return {
        "microns": microns,
        "rows": rows,
        "passed": sum(r["status"] == "Pass" for r in rows),
        "unresolved": sum(not r["converged"] for r in rows),
        "target": report["target"],
        "upper_bound": report["method"] == "NSGA-II",
        "floor": report["floor"],
        "minimum": report["minimum"],
        "family": nominal.family,
        "mesh_mm": [COARSE, FINE, 0.3],
    }


def run_study(folder, microns):
    raw = (folder / "report.json").read_bytes()
    result = study(json.loads(raw), microns)
    StudyCache.width(folder, microns, raw).write(result)
    return result


def as_csv(result):
    stream = io.StringIO()
    keys = [
        "offset_mm",
        "width_mm",
        "mesh_mm",
        "initial_ratio",
        "initial_stiffness",
        "ratio",
        "stiffness",
        "volume_mm3",
        "coarse_ratio",
        "coarse_stiffness",
        "ratio_change",
        "stiffness_change",
        "imbalance",
        "converged",
        "status",
    ]
    context = {
        k: result[k]
        for k in ("family", "microns", "target", "upper_bound", "floor", "minimum")
    }
    writer = csv.DictWriter(stream, fieldnames=[*context, *keys])
    writer.writeheader()
    for row in result["rows"]:
        writer.writerow({**context, **row})
    return stream.getvalue()
