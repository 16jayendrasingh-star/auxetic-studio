import json
from types import SimpleNamespace

import numpy as np
import pytest

from auxetic import dashboard


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    return dashboard.app.test_client()


def test_workspace(client):
    assert b"Auxetic Studio" in client.get("/").data
    assert client.get("/result/demo").status_code == 404
    assert client.get("/file/demo/other.txt").status_code == 404
    assert client.get("/file/unknown/report.json").status_code == 404


def test_history_and_field(client, tmp_path):
    path = tmp_path / "web-abc"
    path.mkdir()
    report = {"best": None, "success": False, "seed": 7, "target": -1, "depth_mm": 3}
    (path / "report.json").write_text(json.dumps(report))
    assert client.get("/runs").json["records"][0]["ratio"] is None
    assert client.get("/field/web-abc").status_code == 404
    np.savez(path / "field.npz", uv=np.zeros((3, 2)))
    assert len(client.get("/field/web-abc").json["uv"]) == 3


def test_reconnect(client, tmp_path, monkeypatch):
    monkeypatch.setattr(
        dashboard, "active", SimpleNamespace(name="web-x", is_alive=lambda: True)
    )
    monkeypatch.setattr(dashboard, "settings", {"target": -0.5, "depth": 3})
    assert client.get("/runs").json["active"] == "web-x"
    assert client.get("/result/web-x").json["leader"] is None
    rows = [{"margin": -1, "ratio": -0.5}, {"margin": 0.1, "ratio": -0.6, "cell": {}}]
    (tmp_path / "web-x.progress").write_text(json.dumps(rows))
    data = client.get("/result/web-x").json
    assert data["leader"] == rows[1]
    assert len(data["rings"]) == 14


@pytest.mark.parametrize(
    "field,value",
    [
        ("minimum", 0.1),
        ("depth", -1),
        ("seed", True),
        ("generations", 31),
        ("target", "bad"),
    ],
)
def test_invalid_inputs(client, field, value):
    data = {"minimum": 0.8, "depth": 3, "seed": 7, "generations": 5, "target": -0.5}
    data[field] = value
    assert client.post("/run", json=data).status_code == 400


def test_result_preview(client, tmp_path):
    path = tmp_path / "demo"
    path.mkdir()
    result = {"best": {"cell": {}}, "success": False}
    (path / "report.json").write_text(json.dumps(result))
    assert len(client.get("/result/demo").json["rings"]) == 14
    assert client.get("/file/demo/report.json").json == result
    assert client.get("/file/demo/sheet.stl").status_code == 404


@pytest.mark.parametrize(
    "bad",
    [
        "[]",
        "{",
        "null",
        '{"best": 123}',
        '{"target": "bad", "seed": 7, "depth_mm": 3, "success": false}',
    ],
)
def test_corrupt_history_is_isolated(client, tmp_path, bad, caplog):
    for name, content in [
        ("demo", bad),
        (
            "web-ok",
            json.dumps(
                {
                    "best": None,
                    "seed": 7,
                    "depth_mm": 3,
                    "target": -0.5,
                    "success": False,
                }
            ),
        ),
    ]:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "report.json").write_text(content)
    response = client.get("/runs")
    assert response.json["skipped"] == ["demo"]
    assert [r["name"] for r in response.json["records"]] == ["web-ok"]
    assert "event=report_skipped run=demo" in caplog.text


@pytest.mark.parametrize(
    "content", ["[]", "{", "null", '{"best": 3}', '{"best":{"cell":{"rows":0}}}']
)
def test_unreadable_run_routes(client, tmp_path, content):
    path = tmp_path / "demo"
    path.mkdir()
    (path / "report.json").write_text(content)
    (path / "field.npz").write_bytes(b"bad")
    for url in (
        "result/demo",
        "file/demo/sheet.stl",
        "field/demo",
        "pdf/demo",
        "bundle/demo",
        "convergence/demo",
        "width/demo/50",
    ):
        assert client.get("/" + url).status_code == 409, url
    assert client.post("/curve/demo", json={"percent": 1}).status_code == 409


def test_field_mismatch_blocks_dependent_artifacts(client, tmp_path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "report.json").write_text(
        json.dumps(
            {
                "best": {"cell": {}},
                "success": False,
                "field_sha256": "0" * 64,
            }
        )
    )
    (folder / "field.npz").write_bytes(b"replaced")
    assert client.get("/result/demo").json["field"] is False
    for route in ("field", "pdf", "bundle"):
        assert client.get(f"/{route}/demo").status_code == 409
    assert client.post("/curve/demo", json={"percent": 1}).status_code == 409
