"""Run from the project root. Each worker owns its own Gmsh session."""

import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import perf_counter

from auxetic.geometry import Cell
from auxetic.search import COARSE, evaluate, search


def trial(args):
    seed, random = args
    result = search(seed=seed, random=random)
    name = f"{result['method']}-{seed}"
    Path(f"runs/{name}.json").write_text(json.dumps(result, indent=2))
    best = result["best"]
    return name, best and best["error"], result["success"]


if __name__ == "__main__":
    Path("runs").mkdir(exist_ok=True)
    with open("runs/sweep.csv", "w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "n",
                "angle",
                "width",
                "ratio",
                "stiffness",
                "density",
                "seconds",
                "failure",
            ]
        )
        for n, a, w in [(4, 25, 1)] + [
            (3, a, w) for a in [3, 10, 20, 25, 32, 38] for w in [1, 1.4]
        ]:
            start = perf_counter()
            try:
                r = evaluate(Cell(angle=a, width=w, columns=n, rows=n), COARSE)
                writer.writerow(
                    [
                        n,
                        a,
                        w,
                        r["ratio"],
                        r["stiffness"],
                        r["density"],
                        perf_counter() - start,
                        "",
                    ]
                )
            except ValueError as error:
                writer.writerow(
                    [n, a, w, "", "", "", perf_counter() - start, str(error)]
                )
    with ProcessPoolExecutor(3) as pool:
        for summary in pool.map(
            trial, [(s, r) for s in (7, 11, 23) for r in (False, True)]
        ):
            print(summary, flush=True)
