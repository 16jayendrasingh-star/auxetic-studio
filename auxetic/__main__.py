"""Command-line entry point."""

import argparse
from pathlib import Path

from .geometry import FAMILIES, Cell, sheet
from .inputs import TOLERANCES, validate_run
from .output import preview, save_run
from .search import search


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=FAMILIES, default="reentrant")
    parser.add_argument(
        "--preview", type=Path, help="Draw the reference sheet and exit"
    )
    parser.add_argument("--target", type=float, default=-0.5)
    parser.add_argument("--minimum", type=float, default=0.8)
    parser.add_argument("--depth", type=float, default=3)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--generations", type=int, default=5)
    parser.add_argument(
        "--assisted",
        action="store_true",
        help="Screen 2048 candidates and run one batch of eight FEA checks",
    )
    parser.add_argument(
        "--robust-um",
        type=int,
        choices=TOLERANCES,
        default=0,
        help="Minimize worst error at ± this many micrometers on 3 × 3 and 4 × 4 sheets",
    )
    parser.add_argument("--out", type=Path, default=Path("runs/demo"))
    args = parser.parse_args()
    if args.preview:
        preview(sheet(Cell(family=args.family)), args.preview)
        return
    if args.out.exists():
        parser.error("Choose a new output directory")
    parameters = vars(args).copy()
    del parameters["out"], parameters["preview"]
    try:
        inputs = validate_run(parameters)
    except ValueError as exc:
        parser.error(str(exc))
    report = search(**inputs)
    save_run(report, args.out, args.depth)
    if args.robust_um:
        worst = (report["best"] or {}).get("worst_error")
        print(
            args.out / "report.json",
            "Worst absolute error",
            worst if worst is not None else "unresolved",
        )
    else:
        print(args.out / "report.json", report["best"])
    if not report["success"]:
        parser.exit(1, "No verified target match. See report for candidate checks.\n")


if __name__ == "__main__":
    main()
