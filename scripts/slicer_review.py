"""Inspect PrusaSlicer 2.7.2 output for the demo profile only."""

import csv
import json
import sys
from pathlib import Path

from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from shapely import LineString, Polygon, union_all
from shapely.affinity import translate

from auxetic.geometry import Cell, ribs, sheet


def layers(text):
    if "PrusaSlicer 2.7.2" not in text or "\nM83 " not in text or "\nG90 " not in text:
        raise ValueError("Expected demo profile with absolute XY and relative E")
    xy = None
    result = {}
    for line in text.splitlines():
        if line.startswith(";Z:"):
            z = float(line[3:])
            if z in result:
                raise ValueError("Duplicate layer")
            result[z] = []
        elif line.startswith(";TYPE:"):
            kind = line[6:]
        elif line.startswith(";WIDTH:"):
            width = float(line[7:])
        elif line.startswith(("M82", "G91", "G2 ", "G3 ")):
            raise ValueError("Unsupported coordinates or arcs")
        elif line.startswith("G1 "):
            params = {v[0]: float(v[1:]) for v in line.split(";")[0].split()[1:]}
            if "X" not in params and "Y" not in params:
                continue
            end = (params["X"], params["Y"])
            if params.get("E", 0) > 0:
                if kind not in ("External perimeter", "Gap fill") or xy is None:
                    raise ValueError("Unexpected extrusion")
                result[z].append((LineString([xy, end]), width, kind))
            xy = end
    if list(result) != [i / 5 for i in range(1, 16)]:
        raise ValueError("Expected fifteen 0.2 mm layers")
    return result


def measure(paths, nominal, skeleton):
    footprint = union_all([line.buffer(w / 2) for line, w, _ in paths])
    if not isinstance(footprint, Polygon) or not footprint.covers(skeleton):
        raise ValueError("Disconnected paths or uncovered rib centerline")
    holes = [Polygon(h) for h in footprint.interiors]
    retained = []
    matched = set()
    for ring in nominal.interiors:
        opening = Polygon(ring)
        overlaps = [h.intersection(opening).area / opening.area for h in holes]
        if not overlaps:
            raise ValueError("No open cells")
        retained.append(max(overlaps))
        matched.add(overlaps.index(max(overlaps)))
    if len(matched) != 13 or min(retained) < 0.95:
        raise ValueError("Missing or obstructed cell")
    extra = [h.area for i, h in enumerate(holes) if i not in matched]
    return (
        len(paths),
        len(matched),
        len(extra),
        round(max(extra, default=0), 5),
        round(min(retained) * 100, 3),
        round(100 * footprint.intersection(nominal).area / nominal.area, 3),
    )


def main(gcode, folder):
    cell = Cell(**json.loads(Path("runs/demo/report.json").read_text())["best"]["cell"])
    shape = sheet(cell)
    x, y = shape.envelope.centroid.coords[0]
    nominal = translate(shape, 100 - x, 100 - y)
    skeleton = translate(union_all(list(ribs(cell))), 100 - x, 100 - y)
    data = layers(gcode.read_text())
    rows = [(z, *measure(paths, nominal, skeleton)) for z, paths in data.items()]
    with (folder / "slicer.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "z_mm",
                "extrusions",
                "open_cells",
                "extra_voids",
                "max_extra_mm2",
                "min_opening_pct",
                "rib_area_covered_pct",
            ]
        )
        writer.writerows(rows)
    fig = Figure(figsize=(10, 4.9))
    fig.suptitle("Seed 7  /  PrusaSlicer extrusion paths", size=16, weight="bold")
    for ax, z in zip(fig.subplots(1, 3), (0.2, 1.6, 3.0)):
        paths = data[z]
        for kind, color in [("Gap fill", "#dc8237"), ("External perimeter", "#135874")]:
            lines = [line.coords for line, _, role in paths if role == kind]
            ax.add_collection(
                LineCollection(lines, colors=color, linewidths=1.5, capstyle="round")
            )
        ax.autoscale()
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(f"Layer {round(z * 5)}   /   {z:.1f} mm")
    fig.subplots_adjust(left=0.02, right=0.98, wspace=0.05)
    fig.text(
        0.5,
        0.05,
        "Blue perimeter   •   Orange gap fill   •   Travel omitted",
        ha="center",
    )
    fig.savefig(folder / "slicer.png", dpi=150)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
