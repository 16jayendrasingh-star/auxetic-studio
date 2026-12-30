"""One-factor sensitivity of the Ling reconstruction. No fitting or calibration."""

import csv
import sys
from dataclasses import dataclass

import numpy as np

from .literature import CASES, SCALE, predict
from .nonlinear import constitutive


@dataclass(frozen=True)
class Directional:
    """Add k/8 (|F e_axis|² - 1)² to the unit-E energy."""

    axis: int
    k: float = 0.5

    def __post_init__(self):
        if self.axis not in (0, 1) or not np.isfinite(self.k) or self.k < 0:
            raise ValueError("Invalid directional stiffness")

    def __call__(self, F):
        P, A = constitutive(F)
        v = F[..., :, self.axis]
        strain = ((v * v).sum(axis=-1) - 1) / 2
        P[..., :, self.axis] += self.k * strain[..., None] * v
        A[..., :, self.axis, :, self.axis] += self.k * (
            strain[..., None, None] * np.eye(2) + v[..., :, None] * v[..., None, :]
        )
        return P, A


@dataclass(frozen=True)
class Scenario:
    name: str
    width_delta: float = 0
    clamp: bool = True
    material: Directional | None = None


SCENARIOS = (
    Scenario("baseline"),
    Scenario("thin", -0.1),
    Scenario("thick", 0.1),
    Scenario("sliding", clamp=False),
    Scenario("axial", material=Directional(0)),
    Scenario("transverse", material=Directional(1)),
)


def run(job):
    case, scenario, size = job
    predictions = predict(
        case,
        size,
        width_delta=scenario.width_delta,
        clamp=scenario.clamp,
        material=scenario.material,
    )
    return [
        {
            "model": case.number,
            "scenario": scenario.name,
            "mesh_mm": size,
            "sample": i + 1,
            "rib_mm": round(1.5 * SCALE + scenario.width_delta, 8),
            "clamped": scenario.clamp,
            "reinforcement_axis": scenario.material.axis if scenario.material else None,
            "k": scenario.material.k if scenario.material else 0,
            "strain": r["strain"],
            "predicted_nu": r["ratio"],
            "published_mean_nu": case.measured_nu,
            "residual": r["residual"],
            "imbalance": r["imbalance"],
        }
        for i, r in enumerate(predictions)
    ]


def study(workers=1):
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    jobs = [
        (case, s, size) for case in CASES for s in SCENARIOS for size in (0.8, 0.52)
    ]
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn")
    ) as pool:
        for group in pool.map(run, jobs):
            yield from group


def summaries(rows):
    """Compare matched samples across two meshes and the clamped baseline."""
    values = {
        (int(r["model"]), r["scenario"], float(r["mesh_mm"]), int(r["sample"])): float(
            r["predicted_nu"]
        )
        for r in rows
    }
    if len(values) != len(rows) or len(rows) != len(CASES) * len(SCENARIOS) * 6:
        raise ValueError("Expected one prediction per case, scenario, mesh and sample")
    for case in CASES:
        for scenario in SCENARIOS:

            def group(name, size, model=case.number):
                return np.array([values[model, name, size, i] for i in (1, 2, 3)])

            fine = group(scenario.name, 0.52)
            coarse = group(scenario.name, 0.80)
            baseline = group("baseline", 0.52)
            delta = float(np.max(abs(fine - coarse)))
            error = float(fine.mean() - case.measured_nu)
            yield {
                "model": case.number,
                "scenario": scenario.name,
                "predicted_mean": float(fine.mean()),
                "published_mean": case.measured_nu,
                "change_from_baseline": float((fine - baseline).mean()),
                "signed_error": error,
                "absolute_percent_error": 100 * abs(error / case.measured_nu),
                "max_mesh_delta": delta,
                "ratio_stable": delta <= 0.02,
            }


def write_csv(stream, rows):
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    rows = list(study(parser.parse_args().workers))
    write_csv(sys.stdout, rows)
    write_csv(sys.stderr, list(summaries(rows)))
