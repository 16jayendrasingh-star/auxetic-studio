"""Explicit integration test. Run with python -m pytest tests/replay.py."""

import json
import subprocess
import sys
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile

from test_release import ROOT, check_demo

from auxetic import dashboard


def test_clean_replay(tmp_path, monkeypatch):
    out = tmp_path / "demo"
    subprocess.run(
        [sys.executable, "-m", "auxetic", "--out", out], cwd=ROOT, check=True
    )
    raw = (out / "sheet.stl").read_bytes()
    report = json.loads((out / "report.json").read_bytes())
    check_demo(report, raw)
    assert report["run_id"] == "demo"
    assert (
        report["field_sha256"] == sha256((out / "field.npz").read_bytes()).hexdigest()
    )
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    client = dashboard.app.test_client()
    assert client.get("/result/demo").json["verification"]["eligible"]
    assert client.get("/field/demo").status_code == 200
    assert client.get("/file/demo/sheet.stl").data == raw
    with ZipFile(BytesIO(client.get("/bundle/demo").data)) as bundle:
        assert bundle.read("sheet.stl") == raw
        assert json.loads(bundle.read("verification.json"))["eligible"]
        assert bundle.read("engineering.pdf").startswith(b"%PDF")
    (out / "sheet.stl").write_bytes(raw + b"changed")
    assert client.get("/file/demo/sheet.stl").status_code == 409
    assert client.get("/bundle/demo").status_code == 409
