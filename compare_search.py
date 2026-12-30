"""Compare target matching on fresh seeds. Timings exclude plots and export."""

import csv
import sys

from auxetic.search import search

if __name__ == "__main__":
    writer = csv.writer(sys.stdout)
    writer.writerow(
        [
            "target",
            "seed",
            "method",
            "coarse",
            "fine",
            "seconds",
            "ratio",
            "error",
            "success",
        ]
    )
    for target, seed in [(-0.5, 31), (-0.8, 41), (-1.2, 53)]:
        for assisted in [True, False]:
            r = search(target=target, seed=seed, assisted=assisted)
            b = r["best"] or {}
            writer.writerow(
                [
                    target,
                    seed,
                    r["method"],
                    r["unique"],
                    len(r["checks"]),
                    round(r["search_seconds"], 3),
                    b.get("ratio"),
                    b.get("error"),
                    r["success"],
                ]
            )
            sys.stdout.flush()
