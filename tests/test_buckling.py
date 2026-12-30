import numpy as np
import pytest
from shapely import box

from auxetic.buckling import buckling_study, critical, eigenmode, geometric_blocks
from auxetic.solid import Prism, extension


@pytest.mark.parametrize(
    "height,depth,symmetry", [(2, 0.5, "antisymmetric"), (0.5, 2, "symmetric")]
)
def test_slender_fixed_column(height, depth, symmetry):
    length = 24
    prism = Prism(box(0, 0, length, height), depth, 0.8, 3, poisson=0)
    row = critical(prism, preview=True)
    first = row["first"]
    expected = np.pi**2 * min(height, depth) ** 2 / (3 * length**2)
    assert first["symmetry"] == symmetry
    assert first["strain"] == pytest.approx(expected, rel=0.02)
    assert first["force_per_MPa_N"] == pytest.approx(
        expected * height * depth, rel=0.02
    )
    assert max(r["eigen_residual"] for r in row["modes"]) < 1e-6
    vertices = row["surface"]["normalized_xyz"]
    assert np.max(np.linalg.norm(vertices, axis=1)) == pytest.approx(1)


def test_load_scaling():
    p = Prism(box(0, 0, 12, 2), 1, 0.8, 2)
    s = extension(p).stress
    a, _ = eigenmode(p, geometric_blocks(p, s), True)
    b, _ = eigenmode(p, geometric_blocks(p, 2 * s), True)
    assert a["factor"] == pytest.approx(2 * b["factor"])


def test_mesh_comparison():
    result = buckling_study(box(0, 0, 20, 2), 1)
    assert result["converged"]
    assert result["same_symmetry"]
    assert "surface" not in result["meshes"][0]
    assert len(result["meshes"][1]["surface"]["triangles"]) > 0
