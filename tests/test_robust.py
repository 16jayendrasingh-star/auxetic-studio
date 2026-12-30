import json
from dataclasses import asdict

import pytest

from auxetic import dashboard, robust
from auxetic.search import search
from auxetic.verification import review


def scenarios_pass(data):
    checks = review(data)["rows"]
    return next(c["passed"] for c in checks if c["label"] == "Robust scenarios")


def simulated(cell, size):
    return {
        "cell": asdict(cell),
        "mesh_size": size,
        "ratio": -0.5 + (cell.width - 1.2) * 0.1 + (cell.rows - 3) * 0.01,
        "stiffness": 0.1,
        "margin": 0.054,
        "imbalance": 0,
    }


@pytest.mark.parametrize("family", ["reentrant", "squares", "antitetrachiral"])
def test_minimax_search(monkeypatch, family):
    monkeypatch.setattr(robust, "solve", simulated)
    data = search(generations=1, robust_um=50, family=family)
    assert data["success"] and data["method"] == "Robust GA"
    assert data["evaluations"] == 8 and len(data["correction"]) == 1
    best = data["best"]
    assert best["worst_error"] == pytest.approx(0.01)
    assert len(best["scenarios"]) == 6
    assert all(s["cell"]["family"] == family for s in best["scenarios"])
    assert all(
        s["cell"]["width"] >= 0.8 for r in data["history"] for s in r["scenarios"]
    )
    assert scenarios_pass(json.loads(json.dumps(data)))


def test_nominal_match_cannot_hide_miss(monkeypatch):
    def miss(cell, size):
        row = simulated(cell, size)
        row["ratio"] = -0.5 if cell.rows == 3 else -0.56
        return row

    monkeypatch.setattr(robust, "solve", miss)
    data = search(generations=1, robust_um=25)
    assert data["best"]["error"] == 0 and not data["success"]
    assert not scenarios_pass(data)


@pytest.mark.parametrize("failure", ["soft", "solve", "drift"])
def test_reject_bad_scenario(monkeypatch, failure):
    def broken(cell, size):
        row = simulated(cell, size)
        if cell.rows == 4 and size != 0.7:
            if failure == "solve":
                raise ValueError("failed")
            if failure == "drift":
                row["ratio"] += 0.1 if size == 0.45 else 0.2
            if failure == "soft":
                row["stiffness"] = 0.01
        return row

    monkeypatch.setattr(robust, "solve", broken)
    result = search(generations=1, robust_um=25)
    assert not result["success"]
    assert result["best"]["converged"]
    assert not review(result)["eligible"]


def test_fallback_and_tamper(monkeypatch):
    def fallback(cell, size):
        row = simulated(cell, size)
        if cell.rows == 4 and size == 0.7:
            row["ratio"] -= 0.1
        return row

    monkeypatch.setattr(robust, "solve", fallback)
    data = search(generations=1, robust_um=25)
    assert data["success"]
    assert data["best"]["scenarios"][4]["mesh_size"] == 0.3
    assert scenarios_pass(data)
    data["best"]["scenarios"][4]["intermediate"]["imbalance"] = 0.1
    assert not scenarios_pass(data)
    data["best"]["scenarios"].pop()
    assert not review(data)["eligible"]


def test_feasible_before_error():
    a = {
        "converged": True,
        "margin": 1,
        "error": 0,
        "min_stiffness": 0.01,
        "worst_error": 0.01,
    }
    b = {**a, "min_stiffness": 0.1, "worst_error": 0.04}
    assert robust.choose([a, b]) == b


@pytest.mark.parametrize(
    "extra",
    [
        {"robust_um": True},
        {"robust_um": 99},
        {"minimum": 1.59},
        {"pareto": True},
        {"assisted": True},
    ],
)
def test_reject_inputs(extra):
    args = {"robust_um": 50, **extra}
    with pytest.raises(ValueError):
        search(**args)
    data = {
        "minimum": 0.8,
        "seed": 7,
        "depth": 3,
        "generations": 1,
        "target": -0.5,
        **args,
    }
    assert dashboard.app.test_client().post("/run", json=data).status_code == 400


def test_robust_download_requires_each_sample(monkeypatch, tmp_path):
    from auxetic.geometry import Cell, sheet
    from auxetic.output import export

    monkeypatch.setattr(robust, "solve", simulated)
    data = search(generations=1, robust_um=50)
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "web-test"
    folder.mkdir()
    data["depth_mm"] = 3
    data["stl"] = export(sheet(Cell(**data["best"]["cell"])), 3, folder / "sheet.stl")
    path = folder / "report.json"
    path.write_text(json.dumps(data))
    client = dashboard.app.test_client()
    url = "/file/web-test/sheet.stl"
    assert client.get(url).status_code == 200
    data["best"]["scenarios"][-1]["ratio"] = -0.9
    path.write_text(json.dumps(data))
    assert client.get(url).status_code == 409
