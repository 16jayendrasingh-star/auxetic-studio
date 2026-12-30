import sys

import pytest

from auxetic import __main__, output
from auxetic.inputs import validate_run


@pytest.mark.parametrize(
    "args",
    [
        ["--depth", "0"],
        ["--depth", "nan"],
        ["--depth", "inf"],
        ["--target", "nan"],
        ["--seed", "-1"],
        ["--generations", "0"],
        ["--minimum", "1.6"],
        ["--assisted", "--family", "squares"],
        ["--robust-um", "50", "--assisted"],
    ],
)
def test_cli_rejects_before_search(args, tmp_path, monkeypatch, capsys):
    out = tmp_path / "demo"
    monkeypatch.setattr(sys, "argv", ["auxetic", "--out", str(out), *args])
    monkeypatch.setattr(
        __main__, "search", lambda **kw: pytest.fail("unexpected solve")
    )
    with pytest.raises(SystemExit) as error:
        __main__.main()
    assert error.value.code == 2
    assert "error:" in capsys.readouterr().err
    assert not out.exists()


def test_interactive_limits_only():
    args = {"minimum": 0.8, "depth": 3, "seed": 7, "generations": 31, "target": -0.5}
    assert validate_run(args)["generations"] == 31
    with pytest.raises(ValueError, match="generations"):
        validate_run(args, web=True)


def test_no_partial_frontier(tmp_path, monkeypatch):
    def fail_second(report, path, depth):
        path.mkdir()
        if report.get("index"):
            raise ValueError("failed export")

    monkeypatch.setattr(output, "save", fail_second)
    with pytest.raises(ValueError, match="failed export"):
        output.save_run({"frontier": [{}, {}]}, tmp_path / "demo", 3)
    assert not list(tmp_path.iterdir())


def test_default_cli_mode(tmp_path, monkeypatch):
    out = tmp_path / "demo"
    monkeypatch.setattr(sys, "argv", ["auxetic", "--out", str(out)])

    def solve(**kwargs):
        assert kwargs["robust_um"] == 0
        return {"success": True, "best": None}

    monkeypatch.setattr(__main__, "search", solve)
    monkeypatch.setattr(__main__, "save_run", lambda *args: None)
    __main__.main()


def test_final_run_id_survives_staging(tmp_path, monkeypatch):
    labels = []

    def capture(report, path, depth):
        path.mkdir()
        labels.append((report["run_id"], report["index"]))

    monkeypatch.setattr(output, "save", capture)
    output.save_run({"frontier": [{}, {}]}, tmp_path / "web-demo", 3)
    assert labels == [("web-demo", 0), ("web-demo~1", 1)]
