import numpy as np
import pytest
from scipy.optimize import brentq
from shapely import box

from auxetic import dashboard
from auxetic.mechanics import mesh_polygon
from auxetic.nonlinear import constitutive, tensile_curve


def test_tangent_and_rigid_motion():
    rotation = np.array([[0.0, -1.0], [1.0, 0.0]])
    np.testing.assert_allclose(constitutive(rotation)[0], 0, atol=1e-12)
    f = np.array([[1.15, 0.03], [0.02, 0.94]])
    _, tangent = constitutive(f)
    for i, j in np.ndindex(2, 2):
        delta = np.zeros((2, 2))
        delta[i, j] = 1e-6
        numerical = (constitutive(f + delta)[0] - constitutive(f - delta)[0]) / 2e-6
        np.testing.assert_allclose(numerical, tangent[:, :, i, j], atol=1e-8)
    with pytest.raises(ValueError):
        constitutive(np.diag([-1.0, 1.0]))


def test_linear_limit_and_finite_uniform_extension():
    mesh = mesh_polygon(box(0, 0, 6, 3), 1)
    small = tensile_curve(mesh.p.T, mesh.t.T, 0.00001, 1)[0]
    assert small["ratio"] == pytest.approx(0.35, abs=1e-5)
    assert small["force_per_E_depth"] == pytest.approx(3e-5, rel=1e-4)
    end = tensile_curve(mesh.p.T, mesh.t.T, 0.1, 5)[-1]
    mu = 0.5 / 1.35
    lam = 0.35 / (1 - 0.35**2)
    height = brentq(lambda y: mu * (y * y - 1) + lam * np.log(1.1 * y), 0.8, 1)
    assert end["ratio"] == pytest.approx((1 - height) / 0.1, abs=1e-6)
    assert end["force_per_E_depth"] == pytest.approx(
        3 * mu * (1.1 - height**2 / 1.1), rel=1e-6
    )
    assert end["residual"] < 1e-7 and end["imbalance"] < 1e-5


def test_curve_api(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "demo"
    folder.mkdir()
    mesh = mesh_polygon(box(0, 0, 6, 3), 1)
    np.savez(folder / "field.npz", xy=mesh.p.T, triangles=mesh.t.T)
    client = dashboard.app.test_client()
    for value in [0, 11, True, 2.2]:
        assert client.post("/curve/demo", json={"percent": value}).status_code == 400
    result = client.post("/curve/demo", json={"percent": 5})
    assert len(result.json) == 5
    assert client.post("/curve/demo", json={"percent": 5}).json == result.json
    assert client.get("/pdf/demo?material=Custom&E=-5").status_code == 400


def test_curve_cache_invalidation(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    folder = tmp_path / "demo"
    folder.mkdir()
    field = folder / "field.npz"
    np.savez(field, xy=[1], triangles=[0])
    calls = []

    def solve(xy, *_):
        calls.append(int(xy[0]))
        return calls.copy()

    monkeypatch.setattr(dashboard, "tensile_curve", solve)
    client = dashboard.app.test_client()

    def request_curve():
        return client.post("/curve/demo", json={"percent": 5}).json

    (folder / "neo2d-5.json").write_text("[42]")
    assert request_curve() == request_curve() == [1]
    np.savez(field, xy=[2], triangles=[0])
    assert request_curve() == [1, 2]
    (folder / "report.json").write_text('{"best": {"cell": {}}}')
    assert request_curve() == [1, 2, 2]
    (folder / "neo2d-v2-5.json").write_text("{")
    assert request_curve() == [1, 2, 2, 2]
