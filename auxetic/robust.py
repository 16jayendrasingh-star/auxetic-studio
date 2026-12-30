"""Minimize the largest target error over finite sheets and uniform width offsets."""

from dataclasses import asdict, replace
from math import isfinite

from .geometry import Cell, sheet
from .inputs import TOLERANCES
from .search import (
    COARSE,
    FINE,
    FLOOR,
    DesignProblem,
    refinement_check,
    solve_shape,
    within_limit,
)

METHOD = "Robust GA"


def cases(nominal, microns):
    if type(microns) is not int or microns not in TOLERANCES:
        raise ValueError("Unsupported width variation")
    for n in (3, 4):
        for offset in (0, -microns, microns):
            yield replace(
                nominal,
                rows=n,
                columns=n,
                width=round(nominal.width + offset / 1000, 9),
            )


def solve(cell, size):
    return solve_shape(cell, sheet(cell, 0.6, as_built=True), size)


class RobustProblem(DesignProblem):
    def __init__(self, target, minimum, family, microns):
        low = minimum + microns / 1000
        if low > 1.6:
            raise ValueError("Minimum plus width variation exceeds 1.6 mm")
        super().__init__(target, low, family=family)
        self.microns = microns

    def _evaluate(self, x, out, *args, **kwargs):
        nominal = Cell(
            angle=round(float(x[0]), 6), width=round(float(x[1]), 6), family=self.family
        )
        row = self.screen(nominal)
        out["F"] = row.get("worst_error", 1e6)
        out["G"] = -row.get("margin", -1)
        self.history.append(row)

    def screen(self, nominal):
        if nominal not in self.cache:
            try:
                samples = [solve(c, COARSE) for c in cases(nominal, self.microns)]
                row = {
                    **samples[0],
                    "scenarios": samples,
                    "margin": min(s["margin"] for s in samples),
                    "worst_error": max(abs(s["ratio"] - self.target) for s in samples),
                }
            except (ValueError, RuntimeError) as exc:
                row = {"cell": asdict(nominal), "failure": str(exc)}
            self.cache[nominal] = row
        return self.cache[nominal]


def refine_candidate(row, target):
    samples = []
    for coarse in row["scenarios"]:
        cell = Cell(**coarse["cell"])
        try:
            fine = refinement_check(coarse, solve(cell, FINE), target)
            if samples and not fine["converged"]:
                last = refinement_check(fine, solve(cell, 0.30), target)
                last["intermediate"] = fine
                fine = last
        except (ValueError, RuntimeError) as exc:
            fine = {"cell": coarse["cell"], "converged": False, "failure": str(exc)}
        samples.append(fine)
    result = {**samples[0], "scenarios": samples}
    if all(s["converged"] for s in samples):
        result["worst_error"] = max(s["error"] for s in samples)
        result["min_stiffness"] = min(s["stiffness"] for s in samples)
    return result


def choose(checks):
    # Keep the nominal fields usable for diagnosis when a scenario misses.
    usable = [r for r in checks if r["converged"] and r["margin"] >= 0]
    return min(
        usable,
        key=lambda r: (
            r.get("min_stiffness", 0) < FLOOR,
            r.get("worst_error", float("inf")),
            r["error"],
        ),
        default=None,
    )


def verified(report, coarse, best):
    """Reconstruct all scenario checks, including any third-mesh fallback."""
    nominal = Cell(**best["cell"])
    if nominal.rows != 3 or nominal.columns != 3 or nominal.width > 1.6:
        return False
    expected = cases(nominal, report["robust_um"])
    target = report["target"]
    errors, stiffness = [], []
    for index, (cell, a, b) in enumerate(
        zip(expected, coarse["scenarios"], best["scenarios"], strict=True)
    ):
        if "failure" in b or cell.width < report["minimum"]:
            return False
        levels = [(COARSE, a), (FINE, b)]
        if "intermediate" in b:
            if index == 0:
                return False
            levels = [(COARSE, a), (FINE, b["intermediate"]), (0.30, b)]
        previous = None
        for size, r in levels:
            if (
                r["cell"] != asdict(cell)
                or r["mesh_size"] != size
                or not all(isfinite(r[k]) for k in ("ratio", "stiffness", "imbalance"))
                or not 0 <= r["imbalance"] <= 1e-6
                or r["stiffness"] <= 0
            ):
                return False
            if previous is not None:
                check = refinement_check(previous, r.copy(), target)
                if any(
                    r[k] != check[k]
                    for k in ("converged", "ratio_change", "stiffness_change", "error")
                ):
                    return False
                if check["converged"] != (r is b):
                    return False
            previous = r
        if min(a["stiffness"], b["stiffness"]) < max(FLOOR, report["floor"]):
            return False
        errors.append(abs(b["ratio"] - target))
        stiffness.append(b["stiffness"])
    return (
        all(
            top[k] == top["scenarios"][0][k]
            for top in (coarse, best)
            for k in ("ratio", "stiffness", "imbalance", "mesh_size")
        )
        and max(errors) == best["worst_error"]
        and within_limit(max(errors), 0.05)
        and min(stiffness) == best["min_stiffness"]
    )


def polish(problem, checks):
    """Try one bounded width correction using the two extreme responses."""
    best = choose(checks)
    if not best or "worst_error" not in best:
        return []
    samples = best["scenarios"]
    low, high = (
        fn(range(len(samples)), key=lambda i: samples[i]["ratio"]) for fn in (min, max)
    )
    delta = problem.microns / 1000

    def slope(index):
        start = (index // 3) * 3
        return (samples[start + 2]["ratio"] - samples[start + 1]["ratio"]) / (2 * delta)

    derivative = (slope(low) + slope(high)) / 2
    if abs(derivative) < 1e-8:
        return []
    center = (samples[low]["ratio"] + samples[high]["ratio"]) / 2
    shift = max(-delta, min(delta, (problem.target - center) / derivative))
    cell = Cell(**best["cell"])
    width = max(problem.xl[1], min(1.6, cell.width + shift))
    candidate = replace(cell, width=round(float(width), 6))
    if candidate in problem.cache:
        return []
    row = problem.screen(candidate)
    if row.get("margin", -1) >= 0:
        checks.append(refine_candidate(row, problem.target))
    return [row]
