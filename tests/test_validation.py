import numpy as np
import pytest
from shapely import box

from auxetic.mechanics import mesh_polygon
from auxetic.validation import compare, elements, linear_triangle


@pytest.mark.parametrize("nu", [-0.3, 0, 0.35, 0.49])
def test_analytic_tension(nu):
    mesh = mesh_polygon(box(-2, 1, 4, 4), 0.6)
    row = linear_triangle(mesh, nu, 0.002)
    assert row["ratio"] == pytest.approx(nu, abs=1e-10)
    assert row["stiffness"] == pytest.approx(1)
    assert row["energy"] == pytest.approx(0.5 * 18 * 0.002**2)
    assert max(row["imbalance"], row["work_error"]) < 1e-10


def test_rigid_motion_and_pure_shear():
    mesh = mesh_polygon(box(0, 0, 4, 3), 0.8)
    area, b, law, ids = elements(mesh, 0.35)
    assert area.sum() == pytest.approx(12)
    x, y = mesh.p

    def strains(u):
        return np.einsum("ijk,ik->ij", b, u.ravel()[ids])

    assert np.allclose(strains(np.column_stack([1 - y, x + 2])), 0)
    shear = strains(np.column_stack([y, x]))
    assert np.allclose(shear, [0, 0, 2])
    assert np.allclose(shear @ law, [0, 0, 1 / 1.35])


def test_independent_comparison():
    result = compare(box(0, 0, 3, 2))
    assert result["agreement"]
    assert len(result["linear"]) == 3
    assert len(result["quadratic"]) == 2
