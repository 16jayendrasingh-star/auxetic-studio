import csv
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from auxetic.literature import CASES, benchmark, edge_gauge, specimen, summary
from auxetic.nonlinear import tensile_curve


@pytest.mark.parametrize(
    "case,height,published",
    list(
        zip(
            CASES,
            [115.500, 171.660, 173.496],
            [
                (-3.403, -3.314, -3.404),
                (-4.301, -4.805, -4.935),
                (-1.013, -1.092, -1.075),
            ],
        )
    ),
)
def test_reconstruction(case, height, published):
    shape, gauges = specimen(case)
    assert shape.bounds == pytest.approx((0, 0, height, 76.44), abs=0.0001)
    assert len(shape.interiors) == 17
    area = 54 * 3 * case.post_mm + 48 * 15 * 1.5 / np.sin(np.deg2rad(case.angle_deg))
    assert shape.area == pytest.approx(area * 0.52**2)
    assert len(set(gauges)) == 4
    ratios = -np.array(case.expansions) / case.width_mm / case.strains
    assert ratios == pytest.approx(published, abs=0.0011)
    assert np.mean(ratios) == pytest.approx(case.measured_nu, abs=0.0006)


def test_gauge():
    coords = np.array([(x, y) for x in range(6) for y in (0.0, 10.0)])
    basis = SimpleNamespace(doflocs=coords.T)
    u = coords * 0.01
    u[:, 1] += 2
    u[0, 1] = 100
    assert edge_gauge([1, 2, 3, 4])(basis, u, 0.02) == pytest.approx(-0.5)
    with pytest.raises(ValueError, match="corner"):
        edge_gauge([0.5])(basis, u, 0.02)


def test_clamps_and_targets():
    xy = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    for targets in ([], [0], [0.1, 0.05], [0.11], [0.01, 0.01], [np.nan]):
        with pytest.raises(ValueError, match="sequence"):
            tensile_curve(xy, triangles, targets=targets)
    curve = tensile_curve(
        xy, triangles, targets=[0.01, 0.014], clamp=True, gauge=edge_gauge([0, 1])
    )
    assert [r["strain"] for r in curve] == [0.01, 0.014]
    assert all(r["ratio"] == 0 for r in curve)


def test_reference_results():
    with (Path(__file__).parents[1] / "docs/literature.csv").open() as f:
        rows = [
            {k: float(v) if v else None for k, v in row.items()}
            for row in csv.DictReader(f)
        ]
    assert len(rows) == 27
    for case, error in zip(CASES, [25.38, 27.82, 56.39]):
        group = [r for r in rows if r["model"] == case.number]
        result = summary(group)
        assert result["ratio_stable"] and result["signed_error"] < 0
        assert result["absolute_percent_error"] == pytest.approx(error, abs=0.005)
        for i, strain in enumerate(case.strains):
            samples = [r for r in group if r["sample"] == i + 1]
            assert [r["mesh_mm"] for r in samples] == [1.2, 0.8, 0.52]
            for r in samples:
                assert r["strain"] == pytest.approx(strain)
                assert r["residual"] < 1e-7 and r["imbalance"] < 1e-5
                assert r["published_mean_nu"] == case.measured_nu
                assert r["published_ansys_nu"] == case.published_fea
            assert samples[-1]["mesh_delta"] == pytest.approx(
                abs(samples[-1]["predicted_nu"] - samples[-2]["predicted_nu"])
            )


def test_coarse_solve():
    with pytest.raises(ValueError, match="decrease"):
        benchmark(CASES[0], (0.52, 0.8))
    rows = benchmark(CASES[0], (1.2,))
    assert not summary(rows)["ratio_stable"]
    assert summary(rows)["predicted"] == pytest.approx(-4.218, abs=0.002)
