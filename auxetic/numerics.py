"""Optional numerical checks on one saved design. Print JSON without changing the run."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .adaptive import refine
from .buckling import buckling_study
from .geometry import Cell, sheet
from .homogenization import homogenize
from .solid import solid_study
from .validation import compare

MODES = ("adaptive", "benchmark", "periodic", "solid", "buckling")


def study(mode, cell, depth=None):
    if mode in ("solid", "buckling"):
        if type(depth) not in (int, float) or not 0 < depth <= 1e6:
            raise ValueError("Select a run with a positive saved extrusion depth")
        solver = solid_study if mode == "solid" else buckling_study
        return solver(sheet(cell), depth)
    if mode == "adaptive":
        return refine(sheet(cell))
    if mode == "benchmark":
        return compare(sheet(cell))
    if mode == "periodic":
        return homogenize(cell)
    raise ValueError("Unknown analysis")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    report = json.loads((args.folder / "report.json").read_bytes())
    best = report.get("best")
    if not best:
        parser.error("Select a report containing a refined design")
    cell = Cell(**best["cell"])
    try:
        result = study(args.mode, cell, report.get("depth_mm"))
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(
        json.dumps({"cell": asdict(cell), args.mode: result}, indent=2, allow_nan=False)
    )
