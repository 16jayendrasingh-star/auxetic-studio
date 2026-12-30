import numpy as np
import pytest

from auxetic.dashboard import app
from auxetic.search import FLOOR, search
from auxetic.surrogate import screen, training, validate


def test_reference_snapshot():
    x, y = training()
    assert len(np.unique(x, axis=0)) == len(y) == 247
    assert np.all((x >= 0) & (x <= 1))
    assert np.isfinite(y).all()
    metrics = validate()
    assert metrics["ratio_mae"] < 0.02
    assert metrics["stiffness_mae"] < 0.002


def test_screen_is_repeatable_and_bounded():
    p, estimates = screen(-0.5, 1.59, 7, FLOOR)
    assert p.shape == estimates.shape == (8, 2)
    assert np.all((p[:, 1] >= 1.59) & (p[:, 1] <= 1.6))
    assert len(np.unique(p, axis=0)) == 8
    np.testing.assert_allclose(p, screen(-0.5, 1.59, 7, FLOOR)[0])


def test_model_cannot_approve_export(monkeypatch):
    calls = []

    def solve(cell, size):
        calls.append(size)
        return {
            "cell": vars(cell),
            "ratio": -0.5 if size == 0.7 else -0.8,
            "stiffness": 0.1,
            "margin": 0.054,
        }

    monkeypatch.setattr("auxetic.search.evaluate", solve)
    result = search(assisted=True)
    assert calls == [0.7] * 8 + [0.45] * 3
    assert not result["success"] and result["best"] is None
    assert all("predicted_ratio" in r for r in result["history"])


def test_conflicting_modes():
    with pytest.raises(ValueError):
        search(assisted=True, pareto=True)
    data = {
        "assisted": True,
        "pareto": True,
        "minimum": 0.8,
        "depth": 3,
        "seed": 7,
        "generations": 5,
        "target": -0.5,
    }
    assert app.test_client().post("/run", json=data).status_code == 400


def test_one_failed_refinement_preserves_other_finalists(monkeypatch):
    from dataclasses import asdict

    from auxetic.search import FINE

    failures = []

    def solve(cell, size):
        if size == FINE and not failures:
            failures.append(cell)
            raise RuntimeError("mesh failed")
        return {
            "cell": asdict(cell),
            "mesh_size": size,
            "ratio": -0.5,
            "stiffness": 0.1,
            "margin": 0.054,
        }

    monkeypatch.setattr("auxetic.search.evaluate", solve)
    report = search(assisted=True)
    assert report["success"] and len(report["checks"]) == 3
    assert report["checks"][0]["failure"] == "mesh failed"
    assert report["best"]["cell"] != asdict(failures[0])
