"""RBF regression for screening, trained on a frozen set of coarse FEA runs."""

import csv
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from scipy.stats import qmc

DATA = Path(__file__).with_name("training.csv")
LOW = np.array([3.0, 0.8])
SPAN = np.array([29.0, 0.8])
POOL = 2048


def collect(root, destination):
    """Build a reproducible snapshot from completed, compatible solver reports."""
    files = sorted(root.glob("*.json")) + sorted(root.glob("web-*/report.json"))
    samples = {}
    for path in files:
        data = json.loads(path.read_text())
        for row in data.get("history", []):
            cell = row["cell"]
            if (
                cell.get("family", "reentrant") != "reentrant"
                or row.get("mesh_size") != 0.7
                or row.get("imbalance", 1) > 1e-6
                or [cell[k] for k in ("length", "height", "columns", "rows")]
                != [5, 8, 3, 3]
            ):
                continue
            key = cell["angle"], cell["width"]
            samples[key] = row["ratio"], row["stiffness"]
    with destination.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["angle", "width", "ratio", "stiffness"])
        for key in sorted(samples):
            writer.writerow([*key, *samples[key]])


def training():
    data = np.loadtxt(DATA, delimiter=",", skiprows=1)
    return (data[:, :2] - LOW) / SPAN, data[:, 2:]


def fit(x, y):
    return RBFInterpolator(x, y, smoothing=1e-5, kernel="thin_plate_spline")


def validate():
    """Hold out whole spatial tiles to separate nearby training and test points."""
    x, y = training()
    tiles = np.floor(x * 6).astype(int)
    fold = (tiles[:, 0] + 2 * tiles[:, 1]) % 5
    predicted = np.empty_like(y)
    for i in range(5):
        test = fold == i
        predicted[test] = fit(x[~test], y[~test])(x[test])
    error = np.abs(predicted - y)
    return {
        "samples": len(x),
        "ratio_mae": float(error[:, 0].mean()),
        "ratio_p90": float(np.quantile(error[:, 0], 0.9)),
        "stiffness_mae": float(error[:, 1].mean()),
    }


def screen(target, minimum, seed, floor, count=8):
    x, y = training()
    pool = qmc.LatinHypercube(d=2, seed=seed).random(POOL)
    bound = (minimum - LOW[1]) / SPAN[1]
    pool[:, 1] = bound + pool[:, 1] * (1 - bound)
    prediction = fit(x, y)(pool)
    distance = cKDTree(x).query(pool)[0]
    # Balance predicted fit, constraint risk and distance to observed geometries.
    score = (
        np.abs(prediction[:, 0] - target)
        + 20 * np.maximum(0, floor + 0.003 - prediction[:, 1])
        + 0.05 * distance
    )
    chosen = []
    for radius in (0.055, 0.015, 0):
        for i in np.argsort(score):
            if len(chosen) == count:
                break
            if (
                chosen
                and np.min(np.linalg.norm(pool[chosen] - pool[i], axis=1)) <= radius
            ):
                continue
            chosen.append(i)
    return LOW + pool[chosen] * SPAN, prediction[chosen]


if __name__ == "__main__":
    print(json.dumps(validate(), indent=2))
