from shapely import box

from auxetic.output import export
from auxetic.verification import review, stl_matches


def test_equal_volume_different_hole(tmp_path):
    left = box(0, 0, 10, 10).difference(box(1, 1, 3, 3))
    right = box(0, 0, 10, 10).difference(box(7, 7, 9, 9))
    path = tmp_path / "sample.stl"
    export(left, 3, path)
    assert stl_matches(path.read_bytes(), left, 3)
    assert not stl_matches(path.read_bytes()[:-1], left, 3)
    assert not stl_matches(path.read_bytes() + b"extra", left, 3)
    assert not stl_matches(path.read_bytes(), right, 3)


def test_no_eligible_candidate():
    result = review(
        {
            "best": None,
            "checks": [{"converged": False}, {"converged": True, "margin": -0.1}],
        }
    )
    assert not result["eligible"]
    assert "1 missed mesh convergence" in result["reason"]


def test_missing_solver_records():
    assert not review({"best": {"cell": {}}, "success": True})["eligible"]
