from shapely import box

from auxetic.output import export
from auxetic.verification import review, stl_matches


def test_equal_volume_different_hole(tmp_path):
    left = box(0, 0, 10, 10).difference(box(1, 1, 3, 3))
    right = box(0, 0, 10, 10).difference(box(7, 7, 9, 9))
    path = tmp_path / "sample.stl"
    export(left, 3, path)
    assert stl_matches(path.read_bytes(), left, 3)
    assert not stl_matches(path.read_bytes()[:-1], left, 3)
    assert not stl_matches(path.read_bytes() + b"extra", left, 3)
    assert not stl_matches(path.read_bytes(), right, 3)


def test_no_eligible_candidate():
    result = review(
        {
            "best": None,
            "checks": [{"converged": False}, {"converged": True, "margin": -0.1}],
        }
    )
    assert not result["eligible"]
    assert "1 missed mesh convergence" in result["reason"]


def test_missing_solver_records():
    assert not review({"best": {"cell": {}}, "success": True})["eligible"]


def test_saved_report_rejects_conflicting_evidence():
    import json
    from pathlib import Path
    from zipfile import ZipFile

    from auxetic.search import refinement_check

    with ZipFile(Path(__file__).parents[1] / "docs/demo-bundle.zip") as archive:
        raw = archive.read("sheet.stl")
        data = json.loads(archive.read("report.json"))
    assert review(data, raw)["eligible"]
    for change in [
        {"method": "unknown"},
        {"minimum": 0.1},
        {"floor": -1},
        {"success": "false"},
        {"success": 1},
        {"stl": {**data["stl"], "volume_mm3": 1}},
        {"stl": {**data["stl"], "dimensions_mm": [1, 2, 3]}},
        {"stl": {**data["stl"], "sha256": ""}},
    ]:
        assert not review({**data, **change}, raw)["eligible"]
    fine = data["best"]
    coarse = next(r for r in data["history"] if r["cell"] == fine["cell"])
    pareto = {**data, "method": "NSGA-II", "target": -0.49}
    selected = refinement_check(coarse, fine.copy(), pareto["target"])
    pareto.update(best=selected, checks=[selected], frontier=[selected])
    assert review(pareto, raw)["eligible"]
    assert not review({**pareto, "index": 1}, raw)["eligible"]
    coarse["stiffness"] = 0.045
    fine["stiffness"] = 0.046
    refinement_check(coarse, fine, data["target"])
    data["checks"] = [fine]
    assert fine["converged"]
    assert not review(data, raw)["eligible"]


def test_inclusive_mesh_and_target_limits():
    from auxetic.search import refinement_check, within_limit

    fine = refinement_check(
        {"ratio": -0.52, "stiffness": 0.105},
        {"ratio": -0.50, "stiffness": 0.1},
        -0.55,
    )
    assert fine["converged"] and within_limit(fine["error"], 0.05)
    assert not within_limit(0.05000001, 0.05)
