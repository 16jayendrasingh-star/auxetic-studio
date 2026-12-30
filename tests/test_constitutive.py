from dataclasses import replace

import numpy as np
import pytest
from shapely import box

from auxetic.constitutive import Material, analyze, material, study
from auxetic.geometry import Cell, sheet
from auxetic.mechanics import analyze as original


@pytest.mark.parametrize("angle", [0, 30, 45, 90, -30, 180])
def test_off_axis_uniaxial(angle):
    m = Material(4000, 1000, 550, 0.31, angle)
    row = analyze(box(-1, 0, 9, 3), 0.7, m, 2)
    c, s = np.cos(np.deg2rad(angle)), np.sin(np.deg2rad(angle))
    compliance = (
        c**4 / m.E1 + s**4 / m.E2 + (1 / m.G12 - 2 * m.nu12 / m.E1) * s * s * c * c
    )
    lateral = (1 / m.E1 + 1 / m.E2 - 1 / m.G12) * s * s * c * c - (
        c**4 + s**4
    ) * m.nu12 / m.E1
    assert row["modulus_MPa"] == pytest.approx(1 / compliance)
    assert row["ratio"] == pytest.approx(-lateral / compliance)
    assert row["force_N"] == pytest.approx(0.006 / compliance)
    assert max(row["work_error"], row["imbalance"]) < 1e-9
    assert m.nu21 / m.E2 == pytest.approx(m.nu12 / m.E1)


def test_isotropic_limit():
    m = material({"profile": "isotropic", "E1": 3250, "nu12": 0.35})
    assert np.allclose(m.stiffness(), replace(m, degrees=37).stiffness())
    shape = sheet(Cell(rows=1, columns=1))
    baseline = original(shape, 0.45)
    row = analyze(shape, 0.45, m, 3)
    assert row["ratio"] == pytest.approx(baseline.ratio, abs=1e-8)
    assert row["modulus_MPa"] == pytest.approx(baseline.stiffness * 3250)


def test_shear_and_rotation():
    m = material({"profile": "PLA+CF", "degrees": 0})
    assert np.allclose(m.stiffness() @ [0, 0, 1], [0, 0, 1268])
    assert np.allclose(
        replace(m, degrees=90).stiffness(), m.stiffness()[[1, 0, 2]][:, [1, 0, 2]]
    )
    assert replace(m, degrees=-45).stiffness()[0, 2] == pytest.approx(
        -replace(m, degrees=45).stiffness()[0, 2]
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"degrees": 181},
        {"E1": 0},
        {"G12": -1},
        {"nu12": 2},
        {"nu12": True},
        {"E2": float("inf")},
        {"profile": "PLA"},
        {"foo": 3},
    ],
)
def test_rejected(changes):
    with pytest.raises(ValueError):
        material(
            {
                "profile": "custom",
                "E1": 1000,
                "E2": 1500,
                "G12": 500,
                "nu12": 0.3,
                "degrees": 10,
                **changes,
            }
        )


def test_unresolved_and_bound(monkeypatch):
    from auxetic import constitutive

    def solve(shape, size, mat, depth):
        return {"modulus_MPa": 100, "ratio": -0.6 if size == 0.3 else mat.nu12}

    monkeypatch.setattr(constitutive, "analyze", solve)
    report = {
        "best": {"cell": {}, "ratio": -0.48},
        "depth_mm": 3,
        "target": -0.5,
        "method": "NSGA-II",
    }
    config = {"profile": "isotropic", "E1": 100, "nu12": -0.6}
    assert study(report, config)["within_ratio_limit"]
    report["method"] = "Robust GA"
    assert not study(report, config)["within_ratio_limit"]
    config["nu12"] = 0.3
    assert study(report, config)["within_ratio_limit"] is None


def test_dashboard_study(tmp_path, monkeypatch):
    import json

    from auxetic import dashboard

    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "web-example" / "1"
    folder.mkdir(parents=True)
    report = {
        "best": {"cell": {"rows": 1, "columns": 1}, "ratio": -1.0},
        "depth_mm": 2,
        "target": -0.5,
        "method": "NSGA-II",
    }
    path = folder / "report.json"
    path.write_text(json.dumps(report))
    original = path.read_bytes()
    client = dashboard.app.test_client()
    path_url = "/material-study/web-example~1"
    config = {"profile": "PLA", "degrees": 90}
    assert client.get("/material-profiles").json["profiles"]["PLA"]["E2"] == 3125
    for invalid in (
        [],
        {"profile": "PLA", "degrees": True},
        {"profile": "isotropic", "E1": 3000, "nu12": 0.5},
    ):
        assert client.post(path_url, json=invalid).status_code == 400
    with dashboard.study_lock:
        assert client.post(path_url, json=config).status_code == 409
    result = client.post(path_url, json=config)
    assert result.status_code == 200
    assert result.json["properties"]["E1"] == 3376
    assert result.json["upper_bound"] and len(result.json["meshes"]) == 2
    assert path.read_bytes() == original
    assert len(list(folder.iterdir())) == 1
