import numpy as np
import pytest
from shapely import box

from auxetic.geometry import Cell, sheet
from auxetic.mechanics import analyze
from auxetic.output import export, save
from auxetic.search import search


def test_reference():
    cell = Cell()
    p = sheet(cell)
    dx, dy = cell.pitch
    assert p.is_valid and len(p.interiors) == 13
    assert p.bounds == pytest.approx((-0.5, -0.5, 3 * dx + 0.5, 2 * dy + 8.5))
    assert len(sheet(Cell(columns=1, rows=1)).interiors) == 1


@pytest.mark.parametrize(
    "cell",
    [
        Cell(width=0.7),
        Cell(angle=60),
        Cell(rows=0),
        Cell(length=np.nan),
        Cell(angle=-5),
    ],
)
def test_invalid(cell):
    with pytest.raises(ValueError):
        sheet(cell)


def test_patch():
    result = analyze(box(0, 0, 10, 5), 1)
    assert result.ratio == pytest.approx(0.35, abs=0.01)
    assert result.stiffness == pytest.approx(1, rel=0.02)
    assert result.imbalance < 1e-6


def test_refinement():
    p = sheet(Cell())
    a, b = (analyze(p, size) for size in (0.7, 0.45))
    assert b.ratio < 0
    assert abs(a.ratio - b.ratio) < 0.02
    assert abs(a.stiffness / b.stiffness - 1) < 0.05
    assert max(a.imbalance, b.imbalance) < 1e-6


def test_stl(tmp_path):
    p = sheet(Cell())
    info = export(p, 3, tmp_path / "sheet.stl")
    assert info["volume_mm3"] == pytest.approx(p.area * 3)


def test_miss(tmp_path):
    report = search(target=99, generations=1)
    assert not report["success"]
    save(report, tmp_path / "miss", 3)
    assert (tmp_path / "miss/report.json").exists()
    assert not (tmp_path / "miss/sheet.stl").exists()
