"""Single-page engineering summary generated from saved simulation data."""

import json
from pathlib import Path
from threading import Lock

import numpy as np
from matplotlib.figure import Figure

from .geometry import Cell, sheet

MATERIALS = json.loads((Path(__file__).parent / "static/materials.json").read_text())
render_lock = Lock()


def engineering_pdf(path, stream, material="PLA", young=None):
    if material in MATERIALS:
        young = MATERIALS[material]["E"]
    elif material != "Custom" or young is None or not 0.01 <= young <= 1e6:
        raise ValueError("Invalid material")
    report = json.loads((path / "report.json").read_text())
    best = report["best"]
    cell = Cell(**best["cell"])
    shape = sheet(cell)
    depth = report["depth_mm"]
    height = shape.bounds[3] - shape.bounds[1]
    effective = best["stiffness"] * young
    force = effective * height * depth * 0.001
    fig = Figure(figsize=(8.27, 11.69))

    def label(x, y, text, size=10, bold=False, color="#193347", **kwargs):
        fig.text(
            x,
            y,
            text,
            fontsize=size,
            weight="bold" if bold else "normal",
            color=color,
            **kwargs,
        )

    label(0.07, 0.95, "AUXETIC STUDIO     /     SIMULATION REPORT", 11, True, "#00796f")
    label(
        0.07,
        0.90,
        {
            "reentrant": "Re-entrant honeycomb",
            "squares": "Rotating squares",
            "antitetrachiral": "Anti-tetrachiral hubs",
        }[cell.family],
        23,
        True,
    )
    label(
        0.07,
        0.868,
        f"{report['method']}    /    Seed {report['seed']}    /    {report['evaluations']} evaluations    /    "
        + ("Simulation target met" if report["success"] else "Outside target"),
    )
    for i, (title, value) in enumerate(
        [
            ("Apparent ν", f"{best['ratio']:.4f}"),
            ("Sheet modulus", f"{effective:.2f} MPa"),
            ("Reaction at 0.1%", f"{force:.3f} N"),
        ]
    ):
        label(0.07 + i * 0.30, 0.815, title)
        label(0.07 + i * 0.30, 0.785, value, 15, True, "#00796f")
    with np.load(path / "field.npz") as f:
        xy = f["xy"]
        uv = f["uv"]
        tri = f["triangles"]
        stress = f["von_mises"] * young if "von_mises" in f else None
    for i, title in enumerate(["Vertical displacement (µm)", "Von Mises stress (MPa)"]):
        ax = fig.add_axes([0.07 + i * 0.46, 0.45, 0.39, 0.29])
        ax.set_title(title, fontsize=10)
        ax.set_aspect("equal")
        ax.axis("off")
        if i and stress is None:
            ax.text(0.1, 0.5, "Stress field unavailable")
            continue
        plot = (
            ax.tripcolor(*xy.T, tri, facecolors=stress, cmap="inferno", rasterized=True)
            if i
            else ax.tripcolor(
                *xy.T, tri, uv[:, 1] * 1000, cmap="coolwarm", rasterized=True
            )
        )
        cb = fig.colorbar(plot, ax=ax, orientation="horizontal", pad=0.05, aspect=25)
        cb.ax.tick_params(labelsize=8)
    label(
        0.07,
        0.427,
        "Linear fields on undeformed geometry at 0.1% tension. Stress is averaged per element.",
        9,
    )
    label(0.07, 0.383, "Specimen and verification", 13, True)
    target = "Maximum ν" if report["method"] == "NSGA-II" else "Target ν"
    lines = [
        f"{target} {report['target']:.3f}     |     Area fraction {best['density']:.2%}     |     Volume {shape.area * depth:.1f} mm³",
        f"Angle {cell.angle:.3f}°     |     Link {cell.width:.3f} mm     |     Depth {depth:g} mm     |     {cell.columns} × {cell.rows} array",
        f"{material}     |     Base E {young:g} MPa     |     Assumed base ν 0.35     |     Plane stress",
        f"Mesh {best['mesh_size']} mm     |     ν change {best['ratio_change']:.5f}     |     Stiffness change {best['stiffness_change']:.2%}",
        f"Normalized stiffness {best['stiffness']:.5f}     |     Reaction imbalance {best['imbalance']:.2e}",
    ]
    if report.get("robust_um"):
        worst = best.get("worst_error")
        text = "Unresolved" if worst is None else f"Worst |Δν| {worst:.5f}"
        lines.append(
            f"3 × 3 and 4 × 4     |     Width ±{report['robust_um'] / 1000:g} mm     |     {text}"
        )
    for i, line in enumerate(lines):
        label(0.07, 0.351 - i * 0.029, line)
    if material in MATERIALS:
        label(
            0.07,
            0.195,
            "Source   UltiMaker XY tensile modulus · Open data sheet",
            9,
            True,
            "#00796f",
            url=MATERIALS[material]["url"],
        )
    label(0.07, 0.145, "Interpretation", 11, True)
    label(
        0.07,
        0.115,
        "Simulated finite sheet. Print anisotropy, contact and failure are excluded.",
        9,
    )
    label(
        0.07,
        0.093,
        "Local peaks depend on mesh size. These estimates do not establish a safe load.",
        9,
    )
    label(
        0.07,
        0.052,
        "Run   "
        + path.parent.name.removeprefix(".pending-")
        + " / "
        + path.name.removeprefix(".pending-"),
        8,
    )
    with render_lock:
        fig.savefig(stream, format="pdf", dpi=180)
