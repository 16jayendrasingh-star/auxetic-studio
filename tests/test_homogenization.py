import numpy as np
import pytest
from shapely import Polygon, box
from shapely.affinity import translate

from auxetic.geometry import FAMILIES, Cell
from auxetic.homogenization import effective, homogenize, periodic_cell


@pytest.mark.parametrize("nu", [-0.25, 0.35])
def test_periodic_solid(nu):
    result = effective(box(-3, 1, 2, 4), 0.5, nu)
    expected = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]) / (1 - nu**2)
    assert np.allclose(result["C"], expected, atol=1e-10)
    assert result["Gxy"] == pytest.approx(1 / (2 * (1 + nu)))
    for sample in result["directions"]:
        assert sample["E"] == pytest.approx(1)
        assert sample["nu"] == pytest.approx(nu)
    assert result["sampled_anisotropy"] == pytest.approx(1)


@pytest.mark.parametrize("family", FAMILIES)
def test_periodic_lattices(family):
    result = homogenize(Cell(family=family, width=1.2, angle=15))
    for row in result["meshes"]:
        assert min(row["pairs"]) >= 3 and 0 < row["solid_fraction"] < 1
        assert min(np.linalg.eigvalsh(row["C"])) > 0
        assert max(row["checks"].values()) < 1e-6
        assert row["nu_xy"] / row["Ex"] == pytest.approx(row["nu_yx"] / row["Ey"])
        assert row["nu_xy"] < 0
        if family != "reentrant":
            assert row["Ex"] == pytest.approx(row["Ey"], rel=0.01)
    assert result["converged"] == (
        max(result["relative_changes"].values()) <= 0.05
        and max(result["ratio_changes"].values()) <= 0.02
    )


def test_double_period():
    cell = Cell()
    shape = periodic_cell(cell)
    double = shape.union(translate(shape, xoff=shape.bounds[2] - shape.bounds[0]))
    # Remove sub-femtometre seam edges left by floating-point translation.
    cleaned = double.simplify(1e-9)
    assert cleaned.symmetric_difference(double).area < 1e-10
    a, b = [effective(s, 0.3) for s in (shape, cleaned)]
    for k in ("Ex", "Ey", "Gxy", "nu_xy", "nu_yx"):
        assert a[k] == pytest.approx(b[k], rel=0.01)


def test_unmatched_boundaries():
    with pytest.raises(ValueError, match="Opposite boundary"):
        effective(Polygon([(0, 0), (4, 0), (4, 3), (0, 2)]), 0.5)
