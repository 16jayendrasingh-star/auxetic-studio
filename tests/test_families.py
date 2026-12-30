import numpy as np
import pytest
from shapely import box

from auxetic.dashboard import app
from auxetic.geometry import Cell, sheet
from auxetic.mechanics import analyze, equivalent_stress
from auxetic.output import export
from auxetic.search import search


@pytest.mark.parametrize("family", ["squares", "antitetrachiral"])
def test_rotating_units(family, tmp_path):
    shape = sheet(Cell(family=family, angle=18, width=1.25))
    assert shape.is_valid and len(shape.interiors) == 4
    r = analyze(shape, 0.7)
    assert r.ratio < 0 and r.imbalance < 1e-6
    assert r.von_mises.shape == (r.mesh.nelements,)
    assert np.all(np.isfinite(r.von_mises)) and r.von_mises.min() >= 0
    info = export(shape, 3, tmp_path / "sample.stl")
    assert info["volume_mm3"] == pytest.approx(shape.area * 3, rel=1e-5)


def test_stress_uniaxial():
    r = analyze(box(0, 0, 10, 5), 1)
    np.testing.assert_allclose(r.von_mises, 0.001, atol=1e-10)


def test_stress_pure_shear():
    grad = np.zeros((2, 2, 1, 2))
    grad[0, 1] = 0.0027
    stress = equivalent_stress(grad, 0.35, np.ones((1, 2)))
    assert stress[0] == pytest.approx(0.001 * np.sqrt(3))


@pytest.mark.parametrize("family", ["squares", "antitetrachiral", "unknown"])
def test_training_domain(family):
    with pytest.raises(ValueError):
        search(family=family, assisted=True)
    payload = {
        "family": family,
        "assisted": True,
        "target": -0.5,
        "seed": 7,
        "depth": 3,
        "minimum": 0.8,
        "generations": 5,
    }
    assert app.test_client().post("/run", json=payload).status_code == 400
