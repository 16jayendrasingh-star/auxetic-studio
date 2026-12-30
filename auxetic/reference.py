"""Create a dimensioned reference cell and plot the benchmark sweep."""

import csv
from pathlib import Path

from matplotlib.figure import Figure
from shapely.plotting import plot_polygon

from .geometry import Cell, sheet
from .search import FLOOR


def draw_reference():
    cell = Cell(columns=1, rows=1)
    fig = Figure(figsize=(10, 5), layout="constrained")
    ax, sweep = fig.subplots(1, 2)
    plot_polygon(sheet(cell), ax=ax, add_points=False, color="#136c72", alpha=1)
    ax.set(aspect="equal", xlabel="x (mm)", ylabel="y (mm)", title="Reference cell")
    ax.text(
        cell.run,
        cell.height / 2,
        f"Rib {cell.length} mm at {cell.angle}°\nWidth {cell.width} mm",
        ha="center",
        va="center",
    )
    ax.annotate("", (0, -1), (2 * cell.run, -1), arrowprops={"arrowstyle": "<->"})
    ax.text(cell.run, -1.25, f"{2 * cell.run:.2f} mm", ha="center", va="top")
    ax.annotate("", (-1, 0), (-1, cell.height), arrowprops={"arrowstyle": "<->"})
    ax.text(
        -1.25,
        cell.height / 2,
        f"{cell.height} mm",
        rotation=90,
        ha="right",
        va="center",
    )
    ax.set(xlim=(-2, 10), ylim=(-2, 9))
    with Path("runs/sweep.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if not r["failure"] and r["n"] == "3"]
    for width in sorted({r["width"] for r in rows}):
        group = [r for r in rows if r["width"] == width]
        sweep.scatter(
            [float(r["ratio"]) for r in group],
            [float(r["stiffness"]) for r in group],
            label=f"{width} mm",
        )
    sweep.axhline(FLOOR, color="gray", ls="--", label="Stiffness floor")
    sweep.axvspan(-0.55, -0.45, alpha=0.1, color="green", label="Target band")
    sweep.set(
        title="3 × 3 baseline sweep",
        xlabel="Apparent Poisson’s ratio",
        ylabel="Normalized stiffness",
    )
    sweep.legend()
    fig.savefig("runs/reference.png", dpi=140)


if __name__ == "__main__":
    draw_reference()
