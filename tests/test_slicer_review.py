import csv
from pathlib import Path

import pytest
from shapely import LineString, box

from scripts.slicer_review import layers, measure


def test_profile():
    text = "; PrusaSlicer 2.7.2\nG90 ; absolute\nM83 ; relative\n"
    for i in range(1, 16):
        text += (
            f";Z:{i / 5}\n;TYPE:Gap fill\n;WIDTH:0.7\nG1 X1 Y2\nG1 E2\nG1 X3 Y4 E0.1\n"
        )
    paths = layers(text)
    assert len(paths) == 15
    assert paths[0.2] == [(LineString([(1, 2), (3, 4)]), 0.7, "Gap fill")]
    for bad in [text.replace("M83", "M82"), text.split(";Z:3.0")[0]]:
        with pytest.raises(ValueError):
            layers(bad)


def test_missing_wall_and_blocked_opening():
    line = LineString([(0, 0), (5, 0)])
    with pytest.raises(ValueError, match="uncovered"):
        measure([(line, 0.4, "Gap fill")], box(0, 0, 5, 5), box(1, 1, 2, 2))
    with pytest.raises(ValueError, match="No open cells"):
        measure(
            [(line, 5, "Gap fill")], box(0, -2, 5, 2).difference(box(1, 0, 2, 1)), line
        )


def test_slice_evidence():
    with (Path(__file__).parents[1] / "docs/slicer.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert [float(r["z_mm"]) for r in rows] == [i / 5 for i in range(1, 16)]
    assert all(r["open_cells"] == "13" for r in rows)
    assert min(float(r["min_opening_pct"]) for r in rows) == 99.981
    assert min(float(r["rib_area_covered_pct"]) for r in rows) == 99.705
    assert max(float(r["max_extra_mm2"]) for r in rows) == 0.00295
