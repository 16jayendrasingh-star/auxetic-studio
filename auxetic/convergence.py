"""Re-solve a saved 3 × 3 design across meshes and finite sheet sizes."""

import argparse
import csv
import io
import json
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from .geometry import Cell, sheet
from .search import COARSE, FINE, refinement_check, solve_shape
from .study_cache import StudyCache, versions
from .tolerance import assess

MESHES = (COARSE, FINE, 0.30)
SIZES = (3, 4, 5, 6)
CACHE = "convergence-v2.json"


def provenance(raw):
    return {
        "report_sha256": sha256(raw).hexdigest(),
        "versions": versions("gmsh", "shapely"),
        "meshes_mm": list(MESHES),
        "sizes": list(SIZES),
        "schema": 2,
    }


def study(report):
    best = report["best"]
    nominal = Cell(**best["cell"])
    if (nominal.rows, nominal.columns) != (3, 3) or best["mesh_size"] != FINE:
        raise ValueError("Expected a refined 3 × 3 design")
    rows = []
    for n in SIZES:
        cell = replace(nominal, rows=n, columns=n)
        row = {"size": n, "width_mm": cell.width, "meshes": [], "converged": False}
        rows.append(row)
        try:
            shape = sheet(cell)
            previous = None
            for size in MESHES:
                solve = solve_shape(cell, shape, size)
                if previous is not None:
                    refinement_check(previous, solve, report["target"])
                row["meshes"].append(solve)
                previous = solve
            row.update({k: solve[k] for k in ("ratio", "stiffness", "converged")})
        except (ValueError, RuntimeError) as exc:
            row["failure"] = str(exc)
        row["status"] = assess(row, report)

    reference = rows[0]
    if reference["converged"]:
        for row in rows:
            if row["converged"]:
                row["size_delta"] = row["ratio"] - reference["ratio"]
                row["stiffness_delta"] = row["stiffness"] / reference["stiffness"] - 1
    replay = None
    if len(reference["meshes"]) >= 2:
        fine = reference["meshes"][1]
        replay = {k: fine[k] - best[k] for k in ("ratio", "stiffness")}
    return {
        "cell": asdict(nominal),
        "target": report["target"],
        "upper_bound": report["method"] == "NSGA-II",
        "minimum": report["minimum"],
        "floor": report["floor"],
        "replay_delta": replay,
        "rows": rows,
    }


def cached(folder):
    path = folder / CACHE
    if not path.is_file():
        return None
    source = provenance((folder / "report.json").read_bytes())
    result = StudyCache(path, source).read()
    return None if result is None else {**result, "source": source}


def run(folder):
    raw = (folder / "report.json").read_bytes()
    source = provenance(raw)
    result = study(json.loads(raw))
    StudyCache(folder / CACHE, source).write(result)
    return {**result, "source": source}


def as_csv(result):
    stream = io.StringIO()
    context = {k: result[k] for k in ("target", "upper_bound", "minimum", "floor")}
    context.update(result["cell"], report_sha256=result["source"]["report_sha256"])
    metrics = (
        "mesh_size",
        "ratio",
        "stiffness",
        "imbalance",
        "ratio_change",
        "stiffness_change",
        "converged",
    )
    summary = ("status", "size_delta", "stiffness_delta")
    writer = csv.DictWriter(stream, fieldnames=[*context, *metrics, *summary])
    writer.writeheader()
    for row in result["rows"]:
        for i, size in enumerate(MESHES):
            record = dict(
                context, rows=row["size"], columns=row["size"], mesh_size=size
            )
            if i < len(row["meshes"]):
                record.update({k: row["meshes"][i].get(k) for k in metrics})
            if i == len(MESHES) - 1:
                record.update({k: row.get(k) for k in summary})
            writer.writerow(record)
    return stream.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory containing report.json")
    args = parser.parse_args()
    print(as_csv(run(args.folder)), end="")
