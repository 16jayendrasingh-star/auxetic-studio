"""Checks for the source distribution and archived research evidence."""

import csv
import json
import re
from collections import Counter
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest

from auxetic.verification import review
from scripts.release import NAME, build

ROOT = Path(__file__).resolve().parents[1]
STL = "d7c19dd677546b5df32ac270943684d8046b735a599ec43ed39f43ab84547182"


def check_links(doc, root):
    for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
        if link.startswith(("https://", "http://", "mailto:")):
            continue
        name, _, anchor = link.partition("#")
        path = (doc.parent / name).resolve() if name else doc
        assert path.is_relative_to(root) and path.is_file(), (doc, link)
        if anchor:
            titles = re.findall(r"^#+ (.+)$", path.read_text(), re.MULTILINE)
            assert anchor in {
                re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                for title in titles
            }, (doc, link)


def test_local_links():
    for doc in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
        check_links(doc, ROOT)


@pytest.mark.parametrize("target", ["missing.md", "#wrong"])
def test_broken_link(tmp_path, target):
    doc = tmp_path / "example.md"
    doc.write_text(f"# Heading\n[example]({target})")
    with pytest.raises(AssertionError):
        check_links(doc, tmp_path)


def check_demo(report, raw):
    assert sha256(raw).hexdigest() == STL
    assert review(report, raw)["eligible"]
    assert (report["seed"], report["evaluations"], report["depth_mm"]) == (7, 40, 3)
    best = report["best"]
    assert best["ratio"] == pytest.approx(-0.5172071743148163, abs=1e-8)
    assert best["stiffness"] == pytest.approx(0.2089601745881381, abs=1e-8)


def test_archived_demo():
    with ZipFile(ROOT / "docs/demo-bundle.zip") as bundle:
        assert bundle.testzip() is None
        report = json.loads(bundle.read("report.json"))
        raw = bundle.read("sheet.stl")
        check_demo(report, raw)
        with pytest.raises(AssertionError):
            check_demo(report, raw + b"changed")
        report["best"]["ratio"] += 0.001
        with pytest.raises(AssertionError):
            check_demo(report, raw)


def test_evidence():
    def rows(name, count):
        with (ROOT / f"docs/{name}.csv").open() as f:
            data = list(csv.DictReader(f))
        assert len(data) == count
        return data

    assert sha256((ROOT / "auxetic/training.csv").read_bytes()).hexdigest() == (
        "734df6a8d7b2617ec95fb88a2c5e903545be3856b6a6dfba231157f918abb2d7"
    )
    assert Counter(r["status"] for r in rows("convergence", 48)) == {
        "": 32,
        "Pass": 12,
        "Ratio": 3,
        "Unresolved": 1,
    }
    robust = rows("robust", 12)
    assert Counter(
        r["method"]
        for r in robust
        if r["converged"] == "True"
        and abs(float(r["nu_030"]) + 0.5) <= 0.05
        and float(r["normalized_stiffness_030"]) >= 0.046
    ) == {"GA": 4, "Robust GA": 6}
    assert Counter(
        (r["family"], r["print_deg"])
        for r in rows("material-response", 26)
        if r["converged"] != "True"
    ) == {("antitetrachiral", "0"): 2, ("antitetrachiral", "45"): 2}
    assert all(r["study_mesh_check"] == "True" for r in rows("solid-buckling", 12))


def test_repeatable_inventory():
    first, second = BytesIO(), BytesIO()
    build(ROOT, first)
    build(ROOT, second)
    assert first.getvalue() == second.getvalue()
    with ZipFile(first) as archive:
        lines = archive.read(f"{NAME}/SHA256SUMS").decode().splitlines()
        assert len(lines) + 1 == len(archive.namelist())
        for line in lines:
            digest, name = line.split("  ")
            assert sha256(archive.read(f"{NAME}/{name}")).hexdigest() == digest


@pytest.mark.parametrize(
    "name", ["../escape", "runs/demo", ".venv/bin/python", "/etc/hosts"]
)
def test_reject_paths(tmp_path, name):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/release-files.txt").write_text(name)
    with pytest.raises(ValueError, match="Invalid source"):
        build(tmp_path, BytesIO())
