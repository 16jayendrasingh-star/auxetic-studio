"""Re-solve a saved 3 × 3 design across meshes and finite sheet sizes."""

import argparse
import csv
import io
import json
from dataclasses import asdict, replace
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile

from .geometry import Cell, sheet
from .search import COARSE, FINE, refinement_check, solve_shape
from .tolerance import assess

MESHES = (COARSE, FINE, 0.30)
SIZES = (3, 4, 5, 6)
CACHE = "convergence-v1.json"


def provenance(raw):
    return {
        "report_sha256": sha256(raw).hexdigest(),
        "versions": {
            p: version(p) for p in ("gmsh", "scikit-fem", "numpy", "scipy", "shapely")
        },
        "meshes_mm": list(MESHES),
        "sizes": list(SIZES),
        "schema": 1,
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
    if path.is_file():
        try:
            data = json.loads(path.read_bytes())
            if data["source"] == provenance((folder / "report.json").read_bytes()):
                return data
        except (ValueError, KeyError, TypeError):
            return None


def run(folder):
    raw = (folder / "report.json").read_bytes()
    result = study(json.loads(raw))
    result["source"] = provenance(raw)
    payload = json.dumps(result, indent=2, allow_nan=False)
    with NamedTemporaryFile(dir=folder, delete=False, mode="w") as tmp:
        tmp.write(payload)
    Path(tmp.name).replace(folder / CACHE)
    return result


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
