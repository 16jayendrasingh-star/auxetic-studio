import pytest

from auxetic.geometry import Cell, sheet
from auxetic.output import export
from auxetic.search import frontier, search, shortlist


def design(area, stiffness, ratio):
    return {"area_mm2": area, "stiffness": stiffness, "ratio": ratio}


def test_three_way_dominance():
    light = design(1, 0.1, -0.5)
    stiff = design(3, 0.3, -0.6)
    auxetic = design(2, 0.15, -1)
    dominated = design(2, 0.1, -0.5)
    assert frontier([dominated, auxetic, stiff, light]) == [light, auxetic, stiff]
    assert frontier([]) == []


def test_extremes_retained():
    rows = [design(i, i / 100, -1 / (abs(i - 9) + 1)) for i in range(1, 30)]
    picks = shortlist(rows)
    assert len(picks) == 16
    assert all(rows[i] in picks for i in [0, 8, -1])


def test_infeasible_search(monkeypatch):
    def evaluate(cell, size):
        return {**design(1, 0.1, -0.3), "margin": 0.054, "cell": {}}

    monkeypatch.setattr("auxetic.search.evaluate", evaluate)
    result = search(pareto=True, generations=2)
    assert result["evaluations"] == 16
    assert not result["success"] and result["frontier"] == []


def test_collinear_export(tmp_path):
    shape = sheet(Cell(angle=13.514242, width=1.486753))
    info = export(shape, 3, tmp_path / "sheet.stl")
    assert info["volume_mm3"] == pytest.approx(3 * shape.area, rel=1e-5)
