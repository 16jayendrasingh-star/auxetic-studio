import json

from auxetic import dashboard


def test_numerics_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "web-sample" / "1"
    folder.mkdir(parents=True)
    report = folder / "report.json"
    report.write_text(json.dumps({"best": {"cell": {"angle": 15, "width": 1.2}}}))
    original = report.read_bytes()
    client = dashboard.app.test_client()
    url = "/numerics/web-sample~1/"
    assert client.post(url + "invalid", json={}).status_code == 404
    assert client.post(url + "adaptive").status_code == 415
    with dashboard.study_lock:
        assert client.post(url + "benchmark", json={}).status_code == 409
    result = client.post(url + "periodic", json={})
    assert result.status_code == 200
    assert result.json["run"] == "web-sample~1"
    assert len(result.json["periodic"]["meshes"][1]["directions"]) == 36
    assert report.read_bytes() == original
    report.write_text('{"best":null}')
    assert client.post(url + "adaptive", json={}).status_code == 404


def test_depth_studies(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "demo"
    folder.mkdir()
    report = {"best": {"cell": {"rows": 1, "columns": 1}}}
    path = folder / "report.json"
    path.write_text(json.dumps(report))
    client = dashboard.app.test_client()
    assert client.post("/numerics/demo/solid", json={}).status_code == 422
    report["depth_mm"] = 1.25
    path.write_text(json.dumps(report))
    original = path.read_bytes()
    for mode in ("solid", "buckling"):
        response = client.post("/numerics/demo/" + mode, json={})
        assert response.status_code == 200
        study = response.json[mode]
        assert study["depth_mm"] == 1.25
        assert len(study["meshes"]) == 2
        assert path.read_bytes() == original
