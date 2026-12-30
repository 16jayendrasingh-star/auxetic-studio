"""Constrained search over rib inclination and thickness."""

from dataclasses import asdict
from time import perf_counter

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.algorithms.soo.nonconvex.ga import GA
from pymoo.core.problem import ElementwiseProblem
from pymoo.optimize import minimize
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting

from .geometry import Cell, sheet
from .inputs import validate_search
from .mechanics import analyze

FLOOR = 0.046
COARSE = 0.7
FINE = 0.45


def evaluate(cell, size):
    shape = sheet(cell)
    return solve_shape(cell, shape, size)


def solve_shape(cell, shape, size):
    result = analyze(shape, size)
    if (
        result.imbalance > 1e-6
        or not np.isfinite([result.ratio, result.stiffness, result.imbalance]).all()
        or result.stiffness <= 0
    ):
        raise ValueError("Unreliable solve")
    return {
        "cell": asdict(cell),
        "ratio": result.ratio,
        "stiffness": result.stiffness,
        "margin": result.stiffness - FLOOR,
        "imbalance": result.imbalance,
        "density": shape.area / shape.envelope.area,
        "area_mm2": shape.area,
        "mesh_size": size,
    }


def within_limit(value, limit):
    """Allow only roundoff at inclusive mesh and target error limits."""
    return value <= limit + 1e-12


def refinement_check(row, fine, target):
    """Use identical convergence thresholds for optimization and tolerance checks."""
    fine.update(
        error=abs(fine["ratio"] - target),
        ratio_change=abs(fine["ratio"] - row["ratio"]),
        stiffness_change=abs(row["stiffness"] / fine["stiffness"] - 1),
    )
    fine["converged"] = within_limit(fine["ratio_change"], 0.02) and within_limit(
        fine["stiffness_change"], 0.05
    )
    return fine


def objectives(row):
    return [row["area_mm2"], -row["stiffness"], row["ratio"]]


def frontier(rows):
    if not rows:
        return []
    values = np.array([objectives(row) for row in rows])
    indices = NonDominatedSorting().do(values, only_non_dominated_front=True)
    return sorted((rows[i] for i in indices), key=lambda r: r["area_mm2"])


def shortlist(rows, limit=16):
    """Cover extremes first, then add widely separated objective vectors."""
    if len(rows) <= limit:
        return rows
    values = np.array([objectives(r) for r in rows])
    scaled = (values - values.min(axis=0)) / np.maximum(np.ptp(values, axis=0), 1e-12)
    chosen = list(dict.fromkeys(scaled.argmin(axis=0)))
    while len(chosen) < limit:
        distance = np.linalg.norm(scaled[:, None] - scaled[chosen], axis=2).min(axis=1)
        distance[chosen] = -1
        chosen.append(distance.argmax())
    return [rows[i] for i in chosen]


class DesignProblem(ElementwiseProblem):
    def __init__(self, target, minimum, pareto=False, family="reentrant"):
        self.family = family
        super().__init__(
            n_var=2,
            n_obj=3 if pareto else 1,
            n_ieq_constr=2 if pareto else 1,
            xl=np.array([3.0, minimum]),
            xu=np.array([32.0, 1.6]),
        )
        self.target = target
        self.pareto = pareto
        self.cache = {}
        self.history = []

    def _evaluate(self, x, out, *args, **kwargs):
        angle, width = np.round(x, 6).tolist()
        key = angle, max(width, float(self.xl[1]))
        if key not in self.cache:
            cell = Cell(angle=key[0], width=key[1], family=self.family)
            try:
                self.cache[key] = evaluate(cell, COARSE)
            except (ValueError, RuntimeError) as error:
                self.cache[key] = {"cell": asdict(cell), "failure": str(error)}
        row = self.cache[key]
        out["F"] = abs(row["ratio"] - self.target) if "ratio" in row else 1e6
        out["G"] = -row.get("margin", -1.0)
        if self.pareto:
            out["F"] = objectives(row) if "ratio" in row else [1e6] * 3
            out["G"] = [out["G"], row.get("ratio", 1) - self.target]
        self.history.append(row)


def search(
    target=-0.5,
    seed=7,
    minimum=0.8,
    generations=5,
    random=False,
    progress=None,
    pareto=False,
    assisted=False,
    family="reentrant",
    robust_um=0,
):
    validate_search(
        target,
        seed,
        minimum,
        generations,
        family=family,
        assisted=assisted,
        pareto=pareto,
        robust_um=robust_um,
        random=random,
    )
    started = perf_counter()
    from . import robust

    problem = (
        robust.RobustProblem(target, minimum, family, robust_um)
        if robust_um
        else DesignProblem(target, minimum, pareto, family)
    )
    population = 8
    model = None
    if assisted:
        from .surrogate import POOL, screen, training

        generations = 1
        points, predictions = screen(target, minimum, seed, FLOOR, population)
        problem.evaluate(points)
        for row, prediction in zip(problem.history, predictions, strict=True):
            row["predicted_ratio"], row["predicted_stiffness"] = prediction.tolist()
        model = {
            "type": "Thin-plate RBF",
            "screened": POOL,
            "samples": len(training()[0]),
        }
        if progress:
            progress(problem.history)
    elif random:
        rng = np.random.default_rng(seed)
        problem.evaluate(
            rng.uniform(problem.xl, problem.xu, (population * generations, 2))
        )
    else:
        options = {}
        if progress:
            options["callback"] = lambda algorithm: progress(problem.history)
        minimize(
            problem,
            (NSGA2 if pareto else GA)(pop_size=population),
            ("n_gen", generations),
            seed=seed,
            **options,
        )
    feasible = [r for r in problem.cache.values() if r.get("margin", -1) >= 0]
    feasible.sort(key=lambda r: r.get("worst_error", abs(r["ratio"] - target)))
    checks = []
    candidates = feasible[:3]
    if pareto:
        eligible = [r for r in feasible if r["ratio"] <= target]
        candidates = shortlist(frontier(eligible))
    for row in candidates:
        if robust_um:
            checks.append(robust.refine_candidate(row, target))
            continue
        try:
            fine = evaluate(Cell(**row["cell"]), FINE)
        except (ValueError, RuntimeError) as exc:
            checks.append(
                {"cell": row["cell"], "converged": False, "failure": str(exc)}
            )
            continue
        checks.append(refinement_check(row, fine, target))
    valid = [r for r in checks if r["converged"] and r["margin"] >= 0]
    best = min(valid, key=lambda r: r["error"], default=None)
    if pareto:
        designs = frontier(
            [r for r in valid if r["ratio"] <= target and r["ratio"] < 0]
        )
        best = designs[0] if designs else None
    success = bool(best and (pareto or within_limit(best["error"], 0.05)))
    unique = len(problem.cache)
    if robust_um:
        correction = robust.polish(problem, checks)
        best = robust.choose(checks)
        success = bool(
            best
            and robust.verified(
                {
                    "target": target,
                    "minimum": minimum,
                    "floor": FLOOR,
                    "robust_um": robust_um,
                },
                problem.cache[Cell(**best["cell"])],
                best,
            )
        )
    return {
        **({"robust_um": robust_um, "correction": correction} if robust_um else {}),
        "target": target,
        "family": family,
        "seed": seed,
        "minimum": minimum,
        "generations": generations,
        "method": robust.METHOD
        if robust_um
        else "RBF"
        if assisted
        else "NSGA-II"
        if pareto
        else ("random" if random else "GA"),
        "surrogate": model,
        "search_seconds": perf_counter() - started,
        "frontier": designs if pareto else [],
        "floor": FLOOR,
        "population": population,
        "evaluations": len(problem.history),
        "unique": unique,
        "checks": checks,
        "best": best,
        "success": success,
        "history": problem.history,
    }
