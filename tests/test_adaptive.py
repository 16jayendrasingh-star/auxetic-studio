import numpy as np
import pytest
from shapely import box

from auxetic.adaptive import refine
from auxetic.geometry import Cell, sheet


def test_uniform_patch():
    result = refine(box(0, 0, 5, 3), size=1)
    assert result["converged"] and len(result["steps"]) == 3
    for row in result["steps"]:
        assert row["recovery_norm"] < 1e-12
        assert row["ratio"] == pytest.approx(0.35)
        assert row["stiffness"] == pytest.approx(1)
        assert row["imbalance"] < 1e-9


def test_local_refinement_and_limits():
    shape = sheet(Cell(rows=1, columns=1))
    result = refine(shape, max_steps=2)
    first, second = result["steps"]
    assert first["elements"] < second["elements"] < 4 * first["elements"]
    assert second["recovery_norm"] < first["recovery_norm"]
    assert not result["converged"] and result["reason"] == "step limit"
    limited = refine(shape, max_elements=first["elements"])
    assert not limited["converged"] and limited["reason"] == "element limit"
    assert len(limited["steps"]) == 1
    with pytest.raises(ValueError):
        refine(shape, max_steps=np.inf)
