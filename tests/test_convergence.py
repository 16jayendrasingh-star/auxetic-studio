import csv
import io
import json

import pytest

from auxetic import convergence, dashboard


@pytest.fixture
def report(monkeypatch):
    def solve(cell, shape, size):
        assert cell.rows == cell.columns
        if cell.rows == 6 and size == 0.3:
            raise ValueError("Invalid reaction")
        ratio = {0.7: -0.4, 0.45: -0.5, 0.3: -0.51}[size]
        if cell.rows == 4:
            ratio -= 0.1
        stiffness = 0.09 if cell.rows == 5 and size == 0.3 else 0.1
        return {
            "mesh_size": size,
            "ratio": ratio,
            "stiffness": stiffness,
            "imbalance": 0,
        }

    monkeypatch.setattr(convergence, "solve_shape", solve)
    return {
        "target": -0.5,
        "floor": 0.046,
        "minimum": 0.8,
        "method": "GA",
        "best": {
            "cell": {"width": 1.1},
            "mesh_size": 0.45,
            "ratio": -0.499,
            "stiffness": 0.1,
        },
    }


def test_last_pair_and_replay(report):
    result = convergence.study(report)
    rows = result["rows"]
    assert [r["status"] for r in rows] == ["Pass", "Ratio", "Unresolved", "Unresolved"]
    assert not rows[0]["meshes"][1]["converged"]
    assert result["replay_delta"]["ratio"] == pytest.approx(-0.001)
    assert rows[1]["size_delta"] == pytest.approx(-0.1)
    assert "size_delta" not in rows[2] and "size_delta" not in rows[3]
    assert rows[3]["failure"] == "Invalid reaction"
    assert report["best"]["cell"] == {"width": 1.1}
    report["method"] = "NSGA-II"
    assert convergence.study(report)["rows"][1]["status"] == "Pass"


def test_unresolved_reference(report, monkeypatch):
    solve = convergence.solve_shape

    def changed(cell, shape, size):
        row = solve(cell, shape, size)
        if cell.rows == 3 and size == 0.3:
            row["ratio"] = -0.8
        return row

    monkeypatch.setattr(convergence, "solve_shape", changed)
    result = convergence.study(report)
    assert result["rows"][0]["status"] == "Unresolved"
    assert all("size_delta" not in r for r in result["rows"])


def test_dashboard_cache_and_export(report, tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "web-test" / "1"
    folder.mkdir(parents=True)
    file = folder / "report.json"
    file.write_text(json.dumps(report))
    original = file.read_bytes()
    client = dashboard.app.test_client()
    url = "/convergence/web-test~1"
    assert client.get(url).status_code == 204
    assert client.post(url).status_code == 415
    data = convergence.run(folder)
    assert file.read_bytes() == original
    cache = folder / convergence.CACHE
    saved = cache.read_bytes()
    altered = json.loads(saved)
    altered["result"]["rows"][0]["ratio"] = 100
    cache.write_text(json.dumps(altered))
    assert client.get(url).status_code == 204
    cache.write_bytes(saved)
    assert client.get(url).json == data
    text = client.get(url + "?format=csv").text
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 12
    assert rows[2]["status"] == "Pass"
    assert rows[-1]["ratio"] == "" and rows[-1]["status"] == "Unresolved"
    file.write_text(json.dumps({**report, "target": -1}))
    assert client.get(url).status_code == 204
    assert client.get(url + "?format=csv").status_code == 204


def test_demo_fine_mesh_regression():
    # Rebuild from the published geometry without any private run files.
    from pathlib import Path

    from auxetic.geometry import Cell
    from auxetic.search import evaluate

    path = Path(__file__).resolve().parents[1] / "docs" / "convergence.csv"
    with path.open() as stream:
        sample = next(
            r
            for r in csv.DictReader(stream)
            if r["family"] == "reentrant"
            and r["upper_bound"] == "False"
            and r["rows"] == "3"
            and r["mesh_size"] == "0.3"
        )
    cell = Cell(angle=float(sample["angle"]), width=float(sample["width"]))
    result = evaluate(cell, 0.30)
    assert result["ratio"] == pytest.approx(float(sample["ratio"]), abs=1e-5)
    assert result["stiffness"] == pytest.approx(float(sample["stiffness"]), abs=1e-5)
