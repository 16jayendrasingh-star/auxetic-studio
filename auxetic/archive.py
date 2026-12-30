"""Assemble one verified design and its current optional studies."""

import json
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from . import convergence
from .inputs import TOLERANCES
from .study_cache import StudyCache
from .tolerance import as_csv


def run_bundle(folder, name, checks, raw, pdf_file):
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("engineering.pdf", pdf_file.getvalue())
        files = ["report.json", "field.npz", "geometry.png", "diagnostics.png"]
        archive.writestr(
            "verification.json", json.dumps(checks, indent=2, ensure_ascii=False)
        )
        if checks["eligible"]:
            archive.writestr("sheet.stl", raw)
        for filename in files:
            archive.write(folder / filename, filename)
        study = convergence.cached(folder)
        if study:
            archive.writestr("convergence.json", json.dumps(study, indent=2))
            archive.writestr("convergence.csv", convergence.as_csv(study))
        report_bytes = (folder / "report.json").read_bytes()
        field_bytes = (folder / "field.npz").read_bytes()
        for value in TOLERANCES:
            study = StudyCache.width(folder, value, report_bytes).read()
            if study is not None:
                archive.writestr(f"width-{value}um.csv", as_csv(study))
        for percent in range(1, 11):
            points = StudyCache.curve(folder, percent, field_bytes, report_bytes).read()
            if points is not None:
                archive.writestr(f"neo2d-{percent}.json", json.dumps(points))
        archive.writestr(
            "README.txt",
            f"Auxetic Studio | {name}\nSTL units are mm. Only accepted nominal designs include an STL.\nThe PDF uses the selected material. The JSON and fields use unit E.\nWidth CSVs contain sampled linear simulations. Width and offsets are in mm. Mesh changes compare the final two meshes.\nNonlinear JSON forces are normalized by E and sheet depth. Print and test before relying on simulated performance.\n",
        )
    output.seek(0)
    return output
