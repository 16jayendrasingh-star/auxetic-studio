import numpy as np
import pytest

from auxetic.literature import CASES, specimen
from auxetic.nonlinear import constitutive
from auxetic.sensitivity import Directional


@pytest.mark.parametrize("case", CASES)
def test_fixed_pitch(case):
    base, gauge = specimen(case)
    for change in (-0.1, 0.1):
        shape, points = specimen(case, width_delta=change)
        assert shape.bounds == base.bounds
        assert shape.is_valid and len(shape.interiors) == 17
        band_change = change / np.sin(np.deg2rad(case.angle_deg))
        assert np.array(points) - gauge == pytest.approx(
            np.array([-1, 1, -1, 1]) * band_change / 2
        )
        assert shape.area - base.area == pytest.approx(
            (48 * 7.8 + 54 * 1.56 / 2) * band_change
        )
    for change in (-0.78, np.nan):
        with pytest.raises(ValueError, match="width"):
            specimen(case, width_delta=change)


@pytest.mark.parametrize("axis", [0, 1])
def test_directional(axis):
    material = Directional(axis)
    rotation = np.array([[0.0, -1.0], [1.0, 0.0]])
    np.testing.assert_allclose(material(rotation)[0], 0, atol=1e-12)
    F = np.array([[[1.1, 0.03], [-0.1, 0.97]], [[0.96, 0.12], [0.0, 1.05]]])
    P, A = material(F)
    np.testing.assert_allclose(material(rotation @ F)[0], rotation @ P, atol=1e-12)
    np.testing.assert_allclose(Directional(axis, 0)(F)[0], constitutive(F)[0])
    np.testing.assert_allclose(P[..., 1 - axis], constitutive(F)[0][..., 1 - axis])
    for i, j in np.ndindex(2, 2):
        diff = np.zeros((2, 2))
        diff[i, j] = 1e-6
        numeric = (material(F + diff)[0] - material(F - diff)[0]) / 2e-6
        np.testing.assert_allclose(A[..., i, j], numeric, atol=1e-8)


@pytest.mark.parametrize("axis,k", [(2, 0.5), (1, -1), (0, np.nan)])
def test_invalid_direction(axis, k):
    with pytest.raises(ValueError):
        Directional(axis, k)


def test_stored_study():
    import csv
    from pathlib import Path

    from auxetic.sensitivity import SCENARIOS, summaries

    docs = Path(__file__).parents[1] / "docs"
    with (docs / "literature.csv").open() as f:
        baseline = {
            (r["model"], r["sample"], r["mesh_mm"]): float(r["predicted_nu"])
            for r in csv.DictReader(f)
        }
    with (docs / "sensitivity.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 108
    for row in rows:
        scenario = next(s for s in SCENARIOS if s.name == row["scenario"])
        assert float(row["residual"]) < 1e-7
        assert float(row["imbalance"]) < 1e-5
        assert float(row["rib_mm"]) == pytest.approx(0.78 + scenario.width_delta)
        assert row["clamped"] == str(scenario.clamp)
        assert row["reinforcement_axis"] == (
            str(scenario.material.axis) if scenario.material else ""
        )
        if scenario.name == "baseline":
            ref = baseline[row["model"], row["sample"], row["mesh_mm"]]
            assert float(row["predicted_nu"]) == pytest.approx(ref, abs=1e-8)
    results = list(summaries(rows))
    assert len(results) == 18
    for result in results:
        group = [
            float(r["predicted_nu"])
            for r in rows
            if int(r["model"]) == result["model"]
            and r["scenario"] == result["scenario"]
            and float(r["mesh_mm"]) == 0.52
        ]
        assert result["predicted_mean"] == pytest.approx(sum(group) / 3)
        assert result["ratio_stable"] == (result["max_mesh_delta"] <= 0.02)
    with pytest.raises(ValueError):
        list(summaries(rows[:-1] + rows[:1]))


def test_live_directional_prediction():
    from dataclasses import replace

    from auxetic.sensitivity import SCENARIOS, run

    # Withhold all transverse observations during the solve.
    case = replace(CASES[0], expansions=(), measured_nu=np.nan, published_fea=np.nan)
    scenario = next(s for s in SCENARIOS if s.name == "axial")
    results = run((case, scenario, 0.8))
    assert [r["strain"] for r in results] == list(case.strains)
    assert np.mean([r["predicted_nu"] for r in results]) == pytest.approx(
        -4.298, abs=0.002
    )
