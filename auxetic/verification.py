"""Recheck recorded solver evidence and the exact bytes served to the user."""

from hashlib import sha256
from io import BytesIO
from math import isclose, isfinite

import numpy as np
import trimesh
from shapely import Polygon, union_all
from shapely.errors import GEOSException

from . import robust
from .geometry import Cell, sheet
from .search import COARSE, FINE, FLOOR, refinement_check, within_limit


def stl_matches(raw, shape, depth, metadata=None):
    """Compare the solid with the nominal outline and saved export measurements."""
    # Our binary STL exports have an 84-byte header and 50 bytes per face.
    # Reject damaged lengths before trimesh tries its ASCII fallback.
    if len(raw) < 84 or len(raw) != 84 + 50 * int.from_bytes(raw[80:84], "little"):
        return False
    mesh = trimesh.load_mesh(BytesIO(raw), file_type="stl")
    x0, y0, x1, y1 = shape.bounds
    if not (
        mesh.is_volume
        and mesh.body_count == 1
        and np.allclose(
            mesh.bounds, [[x0, y0, 0], [x1, y1, depth]], atol=1e-5, rtol=1e-6
        )
        and np.isclose(mesh.volume, shape.area * depth, rtol=1e-5)
    ):
        return False
    if metadata is not None:
        dimensions = metadata["dimensions_mm"]
        if not (
            len(dimensions) == 3
            and all(
                isclose(a, b, rel_tol=1e-6, abs_tol=1e-5)
                for a, b in zip(dimensions, mesh.extents, strict=True)
            )
            and isclose(metadata["volume_mm3"], mesh.volume, rel_tol=1e-5)
        ):
            return False
    top = mesh.triangles[
        np.all(np.isclose(mesh.triangles[:, :, 2], depth, rtol=1e-6, atol=1e-8), axis=1)
    ]
    outline = union_all([Polygon(t[:, :2]) for t in top])
    return outline.symmetric_difference(shape).area < 1e-5 * shape.area


def review(report, raw=None):
    """Recompute decisions from saved coarse and refined values. No new solve."""
    try:
        return _review(report, raw)
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        StopIteration,
        ZeroDivisionError,
        IndexError,
        OverflowError,
    ):
        return {
            "rows": [],
            "eligible": False,
            "reason": "Missing or inconsistent solver records.",
        }


def _review(report, raw):
    best = report.get("best")
    rows = []
    result = {"rows": rows, "eligible": False}
    if not best:
        if report.get("method") == robust.METHOD:
            result["reason"] = (
                "No robust finalist with a resolved, sufficiently stiff nominal sheet."
            )
            return result
        candidates = report.get("checks", [])
        if not candidates:
            result["reason"] = "No candidate qualified for refinement."
        else:
            unconverged = sum(not row["converged"] for row in candidates)
            soft = sum(row["converged"] and row["margin"] < 0 for row in candidates)
            result["reason"] = (
                f"No match among {len(candidates)} refined candidates. {unconverged} missed mesh convergence, {soft} fell below the stiffness floor and {len(candidates) - unconverged - soft} missed the ratio limit."
            )
        return result

    def check(label, actual, required, ok):
        rows.append(
            {"label": label, "actual": actual, "required": required, "passed": bool(ok)}
        )

    cell = Cell(**best["cell"])
    coarse = next(
        r
        for r in [*report["history"], *report.get("correction", [])]
        if "ratio" in r and r["cell"] == best["cell"]
    )
    target = report["target"]
    if not all(
        type(v) in (int, float) and isfinite(v)
        for v in (target, report["floor"], report["minimum"])
    ):
        raise ValueError("Invalid acceptance criteria")
    if not 0.8 <= report["minimum"] < 1.6 or report["floor"] < FLOOR:
        raise ValueError("Invalid search limits")
    fine = refinement_check(coarse, best.copy(), target)
    if not all(
        type(r[k]) in (int, float) and isfinite(r[k])
        for r in (coarse, fine)
        for k in ("ratio", "stiffness", "imbalance")
    ):
        raise ValueError("Nonfinite solve")
    result["meshes"] = [
        {k: r[k] for k in ("mesh_size", "ratio", "stiffness", "imbalance")}
        for r in (coarse, fine)
    ]
    if report["method"] not in ("NSGA-II", "GA", "RBF", "random", robust.METHOD):
        raise ValueError("Unknown search method")
    multi = report["method"] == "NSGA-II"
    index = report.get("index", 0)
    check(
        "Apparent ν",
        f"{fine['ratio']:.5f}",
        f"≤ {target:g} and negative" if multi else f"{target:g} ± 0.05",
        (fine["ratio"] <= target and fine["ratio"] < 0)
        if multi
        else within_limit(fine["error"], 0.05),
    )
    floor = report["floor"]
    check(
        "Normalized stiffness",
        f"{coarse['stiffness']:.5f} / {fine['stiffness']:.5f}",
        f"Both ≥ {floor:g}",
        min(coarse["stiffness"], fine["stiffness"]) >= floor,
    )
    check(
        "Link width",
        f"{cell.width:.6g} mm",
        f"≥ {report['minimum']:g} mm",
        cell.width >= report["minimum"],
    )
    check(
        "Change in ν",
        f"{fine['ratio_change']:.5f}",
        "≤ 0.02",
        within_limit(fine["ratio_change"], 0.02),
    )
    check(
        "Stiffness change",
        f"{fine['stiffness_change']:.3%}",
        "≤ 5%",
        within_limit(fine["stiffness_change"], 0.05),
    )
    balance = max(abs(coarse["imbalance"]), abs(fine["imbalance"]))
    check("Force imbalance", f"{balance:.2e}", "≤ 1e-6", balance <= 1e-6)
    same = (
        coarse["mesh_size"] == COARSE
        and fine["mesh_size"] == FINE
        and best["converged"] is True
        and fine["converged"]
        and all(r["imbalance"] >= 0 for r in (coarse, fine))
        and (
            not multi
            or (
                coarse["ratio"] <= target
                and type(index) is int
                and index >= 0
                and report["frontier"][index] == best
            )
        )
        and all(
            isclose(best[k], fine[k], abs_tol=1e-10)
            for k in ("ratio_change", "stiffness_change", "error")
        )
        and best in report["checks"]
        and report.get("family", "reentrant") == cell.family
    )
    check(
        "Saved results",
        "Consistent" if same else "Mismatch",
        "Both mesh records agree",
        same,
    )
    if (
        report["method"] == robust.METHOD
        or "robust_um" in report
        or "scenarios" in best
    ):
        passed = report["method"] == robust.METHOD and robust.verified(
            report, coarse, best
        )
        check(
            "Robust scenarios",
            "All passed" if passed else "Review",
            "All six within limits",
            passed,
        )
    if report.get("success") is not True:
        result["reason"] = "The saved search did not meet its acceptance criteria."
        return result
    if raw:
        digest = sha256(raw).hexdigest()
        result["stl_sha256"] = digest
        expected = report.get("stl", {}).get("sha256")
        if "sha256" in report.get("stl", {}) or "field_sha256" in report:
            check(
                "STL checksum",
                "Match" if expected == digest else "Changed",
                "Original export",
                digest == expected,
            )
        try:
            valid = stl_matches(
                raw,
                sheet(cell, report["minimum"]),
                report["depth_mm"],
                report.get("stl"),
            )
        except (
            ValueError,
            TypeError,
            IndexError,
            KeyError,
            OverflowError,
            GEOSException,
            AttributeError,
        ):
            # Malformed STL parsers may raise format-specific exceptions.
            valid = False
    else:
        valid = False
    check(
        "STL geometry",
        "Matched" if valid else "Missing or invalid",
        "One solid, outline, bounds and volume",
        valid,
    )
    result["eligible"] = all(r["passed"] for r in rows)
    if not result["eligible"]:
        result["reason"] = (
            "Saved data or STL failed reinspection. Re-run the design before exporting."
        )
    return result
