"""External, uncalibrated comparison with Ling (ANU, 2017), Chapter 6."""

from dataclasses import dataclass
from itertools import pairwise
from math import radians, sin, tan

import numpy as np
from shapely import Polygon, box, union_all

from .mechanics import mesh_polygon
from .nonlinear import tensile_curve

SOURCE = "https://openresearch-repository.anu.edu.au/bitstreams/447b5f08-322d-4b33-aa69-5b79a698cd69/download"
SCALE = 0.52


@dataclass(frozen=True)
class TestCase:
    number: int
    post_mm: float
    angle_deg: float
    width_mm: float
    height_mm: float
    extensions: tuple
    expansions: tuple
    measured_nu: float
    published_fea: float

    @property
    def strains(self):
        return tuple(d / self.height_mm for d in self.extensions)


# Table 6-1 dimensions before scaling, Appendix C measured dimensions and
# stage-62 displacements, Tables 6-2 and 6-3 experimental means and ANSYS.
CASES = (
    TestCase(
        1,
        33,
        30,
        76,
        114.5,
        (2.883, 2.919, 3.021),
        (6.510, 6.421, 6.827),
        -3.374,
        -4.279,
    ),
    TestCase(
        2,
        42,
        30,
        76.5,
        169.5,
        (3.035, 2.856, 2.682),
        (5.891, 6.193, 5.973),
        -4.680,
        -6.045,
    ),
    TestCase(
        3,
        33,
        60,
        76,
        171.5,
        (2.975, 2.932, 3.002),
        (1.336, 1.419, 1.429),
        -1.060,
        -1.690,
    ),
)


def specimen(case, *, width_delta=0.0):
    """Local x is the loading axis. Local y spans the photographed width."""
    a, b, c, d = np.array([1.5, 3.0, 15.0, case.post_mm]) * SCALE
    theta = radians(case.angle_deg)
    if not np.isfinite(width_delta) or a + width_delta <= 0:
        raise ValueError("Invalid rib width")
    # Keep rib centre lines and repeat pitch fixed as junctions move.
    d += width_delta / (2 * sin(theta))
    a += width_delta
    band = a / sin(theta)
    rise = c / tan(theta)
    pitch = 2 * d - rise - band
    parts = []
    gauges = []
    for j in range(6):
        edge = j * pitch + d
        if 0 < j < 5:
            gauges.append(edge - (rise + band if j % 2 else 0))
        for i in range(9):
            y = i * (b + c)
            valley = (i + j) % 2 == 0
            x = edge if valley else edge - rise - band
            if valley:
                parts.append(box(x - d, y, x, y + b))
            else:
                parts.append(box(x, y, x + d, y + b))
            if i < 8:
                start = edge - band if valley else edge - rise - band
                end = edge - rise - band if valley else edge - band
                parts.append(
                    Polygon(
                        [
                            (start, y + b),
                            (start + band, y + b),
                            (end + band, y + b + c),
                            (end, y + b + c),
                        ]
                    )
                )
    # Snap coincident rib boundaries to remove floating-point seams.
    shape = union_all(parts, grid_size=1e-9).simplify(1e-8)
    if (
        not isinstance(shape, Polygon)
        or not shape.is_valid
        or len(shape.interiors) != 17
    ):
        raise ValueError("Invalid specimen")
    return shape, gauges


def edge_gauge(x_positions):
    def observe(basis, u, strain):
        x, y = basis.doflocs

        def side(edge):
            values = []
            for pos in x_positions:
                ids = np.flatnonzero((abs(x - pos) < 1e-7) & (abs(y - edge) < 1e-7))
                if len(ids) != 1:
                    raise ValueError("Missing corner gauge node")
                values.append(u[ids[0], 1])
            return np.mean(values)

        return -(side(y.max()) - side(y.min())) / (strain * np.ptp(y))

    return observe


def predict(case, size, *, width_delta=0.0, clamp=True, material=None):
    shape, gauges = specimen(case, width_delta=width_delta)
    mesh = mesh_polygon(shape, size)
    strains = sorted(case.strains)
    steps = [strains[0] / 3, 2 * strains[0] / 3, *strains]
    curve = tensile_curve(
        mesh.p.T,
        mesh.t.T,
        clamp=clamp,
        material=material,
        gauge=edge_gauge(gauges),
        targets=steps,
    )
    by_strain = {r["strain"]: r for r in curve}
    return [by_strain[s] for s in case.strains]


def benchmark(case, sizes=(1.20, 0.80, 0.52)):
    """Use each measured axial strain. No measured transverse data enter the solver."""
    if (
        not sizes
        or not all(np.isfinite(s) and s > 0 for s in sizes)
        or any(a <= b for a, b in pairwise(sizes))
    ):
        raise ValueError("Mesh sizes must decrease and stay positive")
    rows = []
    shape, _ = specimen(case)
    previous = None
    for size in sizes:
        predictions = predict(case, size)
        for i, r in enumerate(predictions):
            observed = -case.expansions[i] / (case.width_mm * case.strains[i])
            rows.append(
                {
                    "model": case.number,
                    "sample": i + 1,
                    "mesh_mm": size,
                    "nominal_width_mm": shape.bounds[3],
                    "nominal_height_mm": shape.bounds[2],
                    "measured_width_mm": case.width_mm,
                    "measured_height_mm": case.height_mm,
                    "extension_mm": case.extensions[i],
                    "expansion_mm": case.expansions[i],
                    "strain": r["strain"],
                    "recomputed_nu": observed,
                    "predicted_nu": r["ratio"],
                    "sample_error": r["ratio"] - observed,
                    "published_mean_nu": case.measured_nu,
                    "published_ansys_nu": case.published_fea,
                    "residual": r["residual"],
                    "imbalance": r["imbalance"],
                    "mesh_delta": abs(r["ratio"] - previous[i]["ratio"])
                    if previous
                    else None,
                }
            )
        previous = predictions
    return rows


def summary(rows):
    size = min(x["mesh_mm"] for x in rows)
    fine = [r for r in rows if r["mesh_mm"] == size]
    mean = float(np.mean([r["predicted_nu"] for r in fine]))
    measured = fine[0]["published_mean_nu"]
    delta = max(
        (r["mesh_delta"] for r in fine if r["mesh_delta"] is not None), default=None
    )
    return {
        "model": fine[0]["model"],
        "predicted": mean,
        "observed": measured,
        "signed_error": mean - measured,
        "absolute_percent_error": 100 * abs((mean - measured) / measured),
        "max_mesh_delta": delta,
        "ratio_stable": delta is not None and delta <= 0.02,
    }


if __name__ == "__main__":
    import csv
    import json
    import sys

    writer = None
    for case in CASES:
        rows = benchmark(case)
        if writer is None:
            writer = csv.DictWriter(
                sys.stdout, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
        writer.writerows(rows)
        sys.stdout.flush()
        print(json.dumps(summary(rows), allow_nan=False), file=sys.stderr, flush=True)
