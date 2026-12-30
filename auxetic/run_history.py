"""Read just the fields needed for listing a saved run."""

import json
import logging
from math import isfinite

from .geometry import FAMILIES, Cell

logger = logging.getLogger(__name__)


def record(file):
    data = json.loads(file.read_bytes())
    if not isinstance(data, dict):
        raise TypeError("Expected a report object")
    best = data["best"]
    if best is not None and not isinstance(best, dict):
        raise ValueError("Invalid finalist")
    family = data.get("family", "reentrant")
    method = data.get("method", "GA")
    frontier = data.get("frontier", [])
    if (
        family not in FAMILIES
        or not isinstance(method, str)
        or not isinstance(frontier, list)
        or type(data["seed"]) is not int
        or type(data["success"]) is not bool
        or (data["success"] and not best)
    ):
        raise ValueError("Invalid run metadata")
    metrics = ("ratio", "error", "stiffness", "density")
    values = {k: best[k] if best is not None else None for k in metrics}
    numbers = [data["target"], data["depth_mm"]]
    if best is not None:
        cell = Cell(**best["cell"])
        cell.validate(0.8)
        if cell.family != family:
            raise ValueError("Inconsistent family")
        numbers.extend(values.values())
    if not all(type(v) in (int, float) and isfinite(v) for v in numbers):
        raise ValueError("Invalid numeric result")
    return {
        "name": file.parent.name,
        "time": file.stat().st_mtime,
        "target": data["target"],
        **values,
        "depth": data["depth_mm"],
        "seed": data["seed"],
        "success": data["success"],
        "designs": len(frontier),
        "method": method,
        "family": family,
    }


def history(root, current):
    records, skipped = [], []
    for folder in [root / "demo", *root.glob("web-*")]:
        if folder.name == current or folder.is_symlink():
            continue
        file = folder / "report.json"
        if not file.is_file():
            continue
        try:
            records.append(record(file))
        except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
            skipped.append(folder.name)
            logger.warning("event=report_skipped run=%s reason=%s", folder.name, exc)
    return sorted(records, key=lambda row: row["time"], reverse=True), skipped
