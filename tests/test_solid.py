import numpy as np
import pytest
from shapely import box

from auxetic.geometry import Cell, sheet
from auxetic.solid import STRAIN, Prism, components, extension, solid_study


@pytest.mark.parametrize("depth,order,nu", [(0.4, 2, 0.35), (2, 3, 0.2), (5, 3, -0.2)])
def test_free_contraction(depth, order, nu):
    prism = Prism(box(-1, 2, 5, 5), depth, 0.8, order, nu)
    state = extension(prism)
    result = state.summary
    assert result["volume_mm3"] == pytest.approx(18 * depth)
    assert result["ratio"] == pytest.approx(nu)
    assert result["stiffness"] == pytest.approx(1)
    assert result["force_per_MPa_N"] == pytest.approx(3 * depth * STRAIN)
    coeff = state.displacement.reshape(-1, prism.basis.N)
    assert np.allclose(coeff[components(order).index((2, 1))], -nu * STRAIN * depth / 2)
    expected = np.zeros_like(state.stress)
    expected[0, 0, 0] = STRAIN
    assert np.max(abs(state.stress - expected)) < 1e-10


def test_solid_with_openings():
    shape = sheet(Cell(rows=1, columns=1))
    data = solid_study(shape, 2)
    for row in data["meshes"]:
        assert row["volume_mm3"] == pytest.approx(2 * shape.area)
        assert row["ratio"] < 0 and 0 < row["stiffness"] < 1
        assert max(row["imbalance"], row["work_error"], row["residual"]) < 1e-8


@pytest.mark.parametrize("depth", [0, -1, float("nan")])
def test_invalid_depth(depth):
    with pytest.raises(ValueError):
        Prism(box(0, 0, 3, 2), depth, 0.7, 2)
