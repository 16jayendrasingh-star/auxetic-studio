import csv
import io
import json
from dataclasses import asdict
from zipfile import ZipFile

import pytest

from auxetic import dashboard, tolerance
from auxetic.geometry import Cell, sheet
from auxetic.output import export
from auxetic.search import refinement_check
from auxetic.study_cache import StudyCache


@pytest.fixture
def report():
    return {
        "method": "GA",
        "target": -0.5,
        "minimum": 0.8,
        "floor": 0.046,
        "depth_mm": 3,
        "best": {"cell": {"width": 1.55, "family": "squares"}},
        "success": True,
    }


def test_acceptance(report):
    row = {"converged": True, "ratio": -0.75, "width_mm": 1, "stiffness": 0.1}
    assert tolerance.assess(row, report) == "Ratio"
    report["method"] = "NSGA-II"
    assert tolerance.assess(row, report) == "Pass"
    row.update(width_mm=0.7, stiffness=0.01)
    assert tolerance.assess(row, report) == "Width + Stiffness"
    row["converged"] = False
    assert tolerance.assess(row, report) == "Unresolved"


def test_perturbation_does_not_relax_search():
    wider = Cell(family="squares", width=1.75)
    with pytest.raises(ValueError):
        sheet(wider)
    assert sheet(wider, as_built=True).is_valid


def test_refinement_and_failure(report, monkeypatch):
    def solve(cell, shape, size):
        if cell.width == 1.65:
            raise ValueError("Bad mesh")
        ratio = {0.7: -0.6, 0.45: -0.5, 0.3: -0.501}[size]
        return {
            "ratio": ratio,
            "mesh_size": size,
            "stiffness": 0.12,
            "area_mm2": shape.area,
            "imbalance": 0,
        }

    monkeypatch.setattr(tolerance, "solve_shape", solve)
    data = tolerance.study(report, 100)
    assert data["passed"] == 4 and data["unresolved"] == 1
    rows = list(csv.DictReader(io.StringIO(tolerance.as_csv(data))))
    assert [float(r["width_mm"]) for r in rows] == [1.45, 1.5, 1.55, 1.6, 1.65]
    assert rows[2]["mesh_mm"] == "0.3" and rows[-1]["status"] == "Unresolved"
    assert report["best"]["cell"]["width"] == 1.55


@pytest.mark.parametrize("accepted", [True, False])
def test_archive_and_cache(report, tmp_path, monkeypatch, accepted):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    monkeypatch.setattr(
        dashboard, "engineering_pdf", lambda path, file, *args: file.write(b"PDF")
    )
    folder = tmp_path / "demo"
    folder.mkdir()
    report["success"] = accepted
    cell = Cell(**report["best"]["cell"])
    row = {
        "cell": asdict(cell),
        "mesh_size": 0.7,
        "ratio": -0.51,
        "stiffness": 0.1,
        "imbalance": 1e-12,
    }
    fine = refinement_check(row, {**row, "mesh_size": 0.45}, report["target"])
    report.update(
        history=[row],
        best=fine,
        checks=[fine],
        family=cell.family,
        stl=export(sheet(cell), 3, folder / "sheet.stl"),
    )
    (folder / "report.json").write_text(json.dumps(report))
    for name in ["field.npz", "diagnostics.png", "geometry.png"]:
        (folder / name).write_bytes(b"example")
    client = dashboard.app.test_client()
    assert client.get("/width/demo/100").status_code == 204
    assert client.post("/width/demo/99", json={}).status_code == 404
    cache = {
        "family": "squares",
        "rows": [],
        "microns": 100,
        "target": -0.5,
        "upper_bound": False,
        "minimum": 0.8,
        "floor": 0.046,
    }
    (folder / "width-v2-100.json").write_text(json.dumps(cache))
    assert client.get("/width/demo/100").status_code == 204
    original_report = (folder / "report.json").read_bytes()
    monkeypatch.setattr(tolerance, "study", lambda *args: cache)
    tolerance.run_study(folder, 100)
    assert client.get("/width/demo/100").json == cache
    StudyCache.curve(folder, 5, b"example", original_report).write([{"ratio": -0.5}])
    archive = ZipFile(io.BytesIO(client.get("/bundle/demo").data))
    assert ("sheet.stl" in archive.namelist()) == accepted
    assert json.loads(archive.read("verification.json"))["eligible"] == accepted
    assert client.get("/file/demo/sheet.stl").status_code == (200 if accepted else 404)
    assert (
        archive.read("width-100um.csv") == client.get("/width/demo/100?format=csv").data
    )
    assert json.loads(archive.read("neo2d-5.json")) == [{"ratio": -0.5}]
    (folder / "report.json").write_bytes(original_report + b" ")
    for suffix in ("", "?format=csv"):
        assert client.get("/width/demo/100" + suffix).status_code == 204
    stale = ZipFile(io.BytesIO(client.get("/bundle/demo").data))
    assert not {"width-100um.csv", "neo2d-5.json"}.intersection(stale.namelist())
    (folder / "report.json").write_bytes(original_report)
    if accepted:
        original = (folder / "sheet.stl").read_bytes()
        (folder / "sheet.stl").write_bytes(b"changed" + original[7:])
        assert client.get("/file/demo/sheet.stl").status_code == 409
        assert client.get("/bundle/demo").status_code == 409
        assert client.get("/pdf/demo").status_code == 409
        (folder / "sheet.stl").write_bytes(original)
        report["history"][0]["ratio"] = -0.8
        (folder / "report.json").write_text(json.dumps(report))
        assert not client.get("/result/demo").json["verification"]["eligible"]
        assert client.get("/file/demo/sheet.stl").status_code == 409
