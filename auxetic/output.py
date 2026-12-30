"""Verified extrusion and visual diagnostics."""

import json
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh
from matplotlib.figure import Figure
from shapely import constrained_delaunay_triangles, get_coordinates
from shapely.plotting import plot_polygon

from .geometry import Cell, sheet
from .mechanics import analyze
from .verification import stl_matches


def export(shape, depth, path):
    if not np.isfinite(depth) or depth <= 0:
        raise ValueError("Depth must be positive")
    solid = trimesh.creation.extrude_polygon(shape, depth, engine="earcut")
    data = solid.export(file_type="stl")
    from io import BytesIO

    loaded = trimesh.load_mesh(BytesIO(data), file_type="stl")
    if not loaded.is_volume:
        # Earcut may leave open seams along collinear edges between holes.
        triangles = constrained_delaunay_triangles(shape)
        coords = get_coordinates(triangles).reshape(-1, 4, 2)[:, :3]
        vertices, indices = np.unique(
            coords.reshape(-1, 2), axis=0, return_inverse=True
        )
        solid = trimesh.creation.extrude_triangulation(
            vertices, indices.reshape(-1, 3), depth
        )
        data = solid.export(file_type="stl")
        loaded = trimesh.load_mesh(BytesIO(data), file_type="stl")
    if not stl_matches(data, shape, depth):
        raise ValueError("STL failed round-trip verification")
    path.write_bytes(data)
    return {
        "sha256": sha256(data).hexdigest(),
        "dimensions_mm": loaded.extents.tolist(),
        "volume_mm3": float(loaded.volume),
    }


def preview(shape, path):
    fig = Figure(figsize=(6, 6), layout="constrained")
    ax = fig.subplots()
    plot_polygon(shape, ax=ax, add_points=False, color="#136c72", alpha=1)
    ax.set(aspect="equal", xlabel="x (mm)", ylabel="y (mm)", title="Sheet geometry")
    fig.savefig(path, dpi=160)


def save_field(result, path):
    """Keep the finite element solution for the interactive displacement view."""
    np.savez_compressed(
        path,
        xy=result.mesh.p.T,
        triangles=result.mesh.t.T,
        uv=result.displacement.T,
        von_mises=result.von_mises,
    )


def diagnostics(report, shape, path):
    fig = Figure(figsize=(10, 5), layout="constrained")
    left, right = fig.subplots(1, 2)
    best = report["best"]
    r = analyze(shape, best["mesh_size"])
    if (
        not np.allclose(
            [r.ratio, r.stiffness],
            [best["ratio"], best["stiffness"]],
            rtol=1e-6,
            atol=1e-9,
        )
        or r.imbalance > 1e-6
    ):
        raise ValueError("Repeated FEA did not reproduce the selected candidate")
    field = path.with_name("field.npz")
    save_field(r, field)
    report["field_sha256"] = sha256(field.read_bytes()).hexdigest()
    report["peak_element_von_mises_over_E"] = float(r.von_mises.max())
    points = r.mesh.p + 80 * r.displacement
    left.tripcolor(
        *points,
        r.mesh.t.T,
        r.displacement[1] * 1000,
        shading="gouraud",
        cmap="coolwarm",
    )
    fig.colorbar(left.collections[0], ax=left, label="Vertical displacement (µm)")
    left.set(aspect="equal", title="Deformation ×80", xlabel="mm", ylabel="mm")
    errors = [
        row.get("worst_error", abs(row["ratio"] - report["target"]))
        if row.get("margin", -1) >= 0
        else np.inf
        for row in report["history"]
    ]
    n = report["population"]
    multi = report["method"] == "NSGA-II"
    if multi:
        errors = [
            row["area_mm2"]
            if row.get("margin", -1) >= 0 and row["ratio"] <= report["target"]
            else np.inf
            for row in report["history"]
        ]
    right.plot(
        np.arange(1, report["generations"] + 1),
        np.minimum.accumulate(errors)[n - 1 :: n],
        "o-",
    )
    if not multi:
        right.axhline(0.05, color="gray", ls="--")
    right.set(
        title="Least material on search mesh"
        if multi
        else "Best worst-case error on search mesh"
        if report.get("robust_um")
        else "Best feasible error on search mesh",
        xlabel="Generation",
        ylabel="Solid area (mm²)" if multi else "Absolute ratio error",
    )
    fig.savefig(path, dpi=150)


def save(report, directory, depth):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    report["versions"] = {
        p: version(p)
        for p in (
            "gmsh",
            "scikit-fem",
            "numpy",
            "scipy",
            "pymoo",
            "trimesh",
            "shapely",
            "mapbox-earcut",
        )
    }
    report["solver"] = {
        "strain": 0.001,
        "poisson": 0.35,
        "young_MPa": 1,
        "gauge_fraction": 0.6,
    }
    report["depth_mm"] = depth
    if report["best"]:
        shape = sheet(Cell(**report["best"]["cell"]), report["minimum"])
        preview(shape, directory / "geometry.png")
        diagnostics(report, shape, directory / "diagnostics.png")
        if report["success"]:
            report["stl"] = export(shape, depth, directory / "sheet.stl")
    (directory / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False)
    )
    if report["best"]:
        from .report import engineering_pdf

        engineering_pdf(directory, directory / "engineering.pdf")


def save_run(report, destination, depth):
    """Expose a run only once all designs and reports have been exported."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".pending-") as temp:
        stage = Path(temp) / "run"
        report["run_id"] = destination.name
        if report["frontier"]:
            report["index"] = 0
        save(report, stage, depth)
        for index, design in enumerate(report["frontier"][1:], start=1):
            save(
                {
                    **report,
                    "best": design,
                    "index": index,
                    "run_id": f"{destination.name}~{index}",
                },
                stage / str(index),
                depth,
            )
        stage.rename(destination)
