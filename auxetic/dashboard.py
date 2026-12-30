"""Loopback-only dashboard. Run Gmsh in a dedicated process."""

import json
from concurrent.futures import ProcessPoolExecutor
from io import BytesIO
from multiprocessing import get_context
from pathlib import Path
from threading import Lock
from uuid import uuid4

import numpy as np
from flask import Flask, abort, jsonify, request, send_file, send_from_directory

from . import constitutive, convergence, numerics
from .archive import run_bundle
from .geometry import Cell, sheet
from .inputs import TOLERANCES, validate_run
from .nonlinear import tensile_curve
from .output import save_run
from .report import engineering_pdf
from .run_history import history
from .search import search
from .study_cache import StudyCache
from .tolerance import as_csv, run_study
from .verification import review

ROOT = Path.cwd() / "runs"
app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=2048, TRUSTED_HOSTS=["localhost", "127.0.0.1"])
lock = Lock()
curve_lock = Lock()
study_lock = Lock()
active = None
settings = None


def worker(path, inputs):
    depth = inputs.pop("depth")

    def progress(rows):
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(rows))
        temp.replace(path.with_suffix(".progress"))

    try:
        report = search(**inputs, progress=progress)
        report["index"] = 0
        save_run(report, path, depth)
        app.logger.info(
            "event=search_completed run=%s success=%s", path.name, report["success"]
        )
    except Exception:
        app.logger.exception("event=search_failed run=%s", path.name)
        raise
    finally:
        path.with_suffix(".progress").unlink(missing_ok=True)
        path.with_suffix(".tmp").unlink(missing_ok=True)


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.post("/run")
def start():
    global active, settings
    data = request.get_json()
    try:
        validate_run(data, web=True)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with lock:
        if active and active.is_alive():
            abort(409)
        ROOT.mkdir(exist_ok=True)
        name = "web-" + uuid4().hex
        active = get_context("spawn").Process(
            target=worker, args=(ROOT / name, data), name=name
        )
        active.start()
        settings = data
        app.logger.info("event=search_started run=%s seed=%s", name, data["seed"])
    return jsonify(name=name)


def directory(name):
    name, separator, index = name.partition("~")
    if name != "demo" and not (name.startswith("web-") and name[4:].isalnum()):
        abort(404)
    if separator:
        if not index.isdigit() or len(index) > 2:
            abort(404)
        return ROOT / name / index
    return ROOT / name


@app.get("/runs")
def runs():
    with lock:
        current = active.name if active and active.is_alive() else None
    records, skipped = history(ROOT, current)
    return jsonify(active=current, records=records, skipped=skipped)


@app.get("/field/<name>")
def field(name):
    file = directory(name) / "field.npz"
    if not file.is_file():
        abort(404)
    with np.load(file) as values:
        return jsonify({key: values[key].tolist() for key in values.files})


def outline(candidate):
    shape = sheet(Cell(**candidate["cell"]))
    return [list(r.coords) for r in [shape.exterior, *shape.interiors]]


@app.get("/result/<name>")
def result(name):
    path = directory(name)
    with lock:
        if active and active.name == name and active.is_alive():
            file = path.with_suffix(".progress")
            try:
                rows = json.loads(file.read_text())
            except FileNotFoundError:
                rows = []
            leader = min(
                (
                    r
                    for r in rows
                    if r.get("margin", -1) >= 0
                    and (not settings.get("pareto") or r["ratio"] <= settings["target"])
                ),
                key=lambda r: (
                    r["area_mm2"]
                    if settings.get("pareto")
                    else r.get("worst_error", abs(r["ratio"] - settings["target"]))
                ),
                default=None,
            )
            return jsonify(
                running=True,
                history=rows,
                inputs=settings,
                leader=leader,
                rings=outline(leader) if leader else None,
                depth_mm=settings["depth"],
            )
    file = path / "report.json"
    if not file.exists():
        abort(404)
    data = json.loads(file.read_text())
    data["verification"], _ = audit_files(path, data)
    data["field"] = (path / "field.npz").is_file()
    if data["best"]:
        data["rings"] = outline(data["best"])
    return jsonify(data)


@app.route("/width/<name>/<int:microns>", methods=["GET", "POST"])
def width(name, microns):
    folder = directory(name)
    if microns not in TOLERANCES or not (folder / "field.npz").is_file():
        abort(404)
    report = folder / "report.json"
    if not report.is_file():
        abort(404)
    data = StudyCache.width(folder, microns, report.read_bytes()).read()
    if data is not None:
        if request.args.get("format") == "csv":
            return send_file(
                BytesIO(as_csv(data).encode()),
                mimetype="text/csv",
                as_attachment=True,
                download_name=f"{name}-{microns}um.csv",
            )
        return jsonify(data)
    if request.method == "GET":
        return "", 204
    if not request.is_json:
        abort(415)
    if not study_lock.acquire(blocking=False):
        return jsonify(
            error="Another study is already running. Try again shortly."
        ), 409
    try:
        with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
            return jsonify(pool.submit(run_study, folder, microns).result())
    finally:
        study_lock.release()


@app.route("/convergence/<name>", methods=["GET", "POST"])
def convergence_study(name):
    folder = directory(name)
    path = folder / "report.json"
    if not path.is_file() or not json.loads(path.read_bytes()).get("best"):
        abort(404)
    if request.method == "GET":
        data = convergence.cached(folder)
        if data is None:
            return "", 204
        if request.args.get("format") == "csv":
            return send_file(
                BytesIO(convergence.as_csv(data).encode()),
                mimetype="text/csv",
                as_attachment=True,
                download_name=f"{name}-convergence.csv",
                max_age=0,
            )
        return jsonify(data)
    if not request.is_json:
        abort(415)
    if not study_lock.acquire(blocking=False):
        return jsonify(
            error="Another study is already running. Try again shortly."
        ), 409
    try:
        with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
            return jsonify(pool.submit(convergence.run, folder).result())
    finally:
        study_lock.release()


@app.get("/material-profiles")
def material_profiles():
    return jsonify(profiles=constitutive.PROFILES, source=constitutive.SOURCE)


@app.post("/material-study/<name>")
def material_study(name):
    path = directory(name) / "report.json"
    if not path.is_file():
        abort(404)
    report = json.loads(path.read_bytes())
    if not report.get("best"):
        abort(404)
    config = request.get_json()
    try:
        constitutive.material(config)
    except (TypeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400
    if not study_lock.acquire(blocking=False):
        return jsonify(
            error="Another study is already running. Try again shortly."
        ), 409
    try:
        # Send only the selected specimen and its original objective.
        inputs = {k: report[k] for k in ("best", "method", "target", "depth_mm")}
        with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
            data = pool.submit(constitutive.study, inputs, config).result()
        return jsonify(run=name, **data)
    except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
        return jsonify(error=str(exc)), 422
    finally:
        study_lock.release()


@app.post("/numerics/<name>/<mode>")
def numerical_check(name, mode):
    path = directory(name) / "report.json"
    if mode not in numerics.MODES or not path.is_file():
        abort(404)
    if not request.is_json:
        abort(415)
    report = json.loads(path.read_bytes())
    best = report.get("best")
    if not best:
        abort(404)
    if not study_lock.acquire(blocking=False):
        return jsonify(
            error="Another study is already running. Try again shortly."
        ), 409
    try:
        cell = Cell(**best["cell"])
        with ProcessPoolExecutor(1, mp_context=get_context("spawn")) as pool:
            result = pool.submit(
                numerics.study, mode, cell, report.get("depth_mm")
            ).result()
        return jsonify(cell=best["cell"], run=name, **{mode: result})
    except (ValueError, RuntimeError, np.linalg.LinAlgError) as exc:
        return jsonify(error=str(exc)), 422
    finally:
        study_lock.release()


def audit_files(folder, data):
    stl = folder / "sheet.stl"
    raw = stl.read_bytes() if data["success"] and stl.is_file() else None
    return review(data, raw), raw


@app.get("/bundle/<name>")
def bundle(name):
    folder = directory(name)
    if not (folder / "field.npz").is_file():
        abort(404)
    data = json.loads((folder / "report.json").read_text())
    checks, raw = audit_files(folder, data)
    if data["success"] and not checks["eligible"]:
        abort(409, description=checks["reason"])
    pdf_file = BytesIO()
    try:
        engineering_pdf(
            folder,
            pdf_file,
            request.args.get("material", "PLA"),
            request.args.get("E", type=float),
        )
    except ValueError:
        abort(400)
    output = run_bundle(folder, name, checks, raw, pdf_file)
    return send_file(
        output,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"{name}.zip",
    )


@app.post("/curve/<name>")
def curve(name):
    path = directory(name)
    field = path / "field.npz"
    if not field.is_file():
        abort(404)
    config = request.get_json()
    if (
        not isinstance(config, dict)
        or type(config.get("percent")) is not int
        or not 1 <= config["percent"] <= 10
    ):
        abort(400)
    percent = config["percent"]
    if not curve_lock.acquire(blocking=False):
        return jsonify(error="Another tensile solve is running."), 409
    try:
        raw = field.read_bytes()
        report = path / "report.json"
        cache = StudyCache.curve(
            path, percent, raw, report.read_bytes() if report.is_file() else b""
        )
        points = cache.read()
        if points is not None:
            return jsonify(points)
        with np.load(BytesIO(raw)) as data:
            points = tensile_curve(
                data["xy"], data["triangles"], percent / 100, max(5, percent)
            )
        cache.write(points)
        return jsonify(points)
    except (ValueError, np.linalg.LinAlgError):
        return jsonify(
            error="Nonlinear solution failed the numerical checks. Try a lower strain."
        ), 422
    finally:
        curve_lock.release()


@app.get("/pdf/<name>")
def pdf(name):
    folder = directory(name)
    if (
        request.args.get("material") == "Custom"
        and not 0.01 <= request.args.get("E", default=0, type=float) <= 1e6
    ):
        abort(400)
    if not (folder / "field.npz").is_file() or not (folder / "report.json").is_file():
        abort(404)
    report = json.loads((folder / "report.json").read_text())
    if report.get("success"):
        checks, _ = audit_files(folder, report)
        if not checks["eligible"]:
            abort(409, description=checks["reason"])
    stream = BytesIO()
    try:
        engineering_pdf(
            folder,
            stream,
            request.args.get("material", "PLA"),
            request.args.get("E", type=float),
        )
    except ValueError:
        abort(400)
    stream.seek(0)
    return send_file(
        stream,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{name}.pdf",
    )


@app.get("/file/<name>/<filename>")
def download(name, filename):
    if filename not in ("sheet.stl", "diagnostics.png", "report.json", "geometry.png"):
        abort(404)
    if filename == "sheet.stl":
        folder = directory(name)
        if not (folder / "report.json").is_file():
            abort(404)
        report = json.loads((folder / "report.json").read_text())
        if not report.get("success"):
            abort(404)
        checks, raw = audit_files(folder, report)
        if not checks["eligible"]:
            abort(409, description=checks["reason"])
        return send_file(
            BytesIO(raw),
            mimetype="model/stl",
            as_attachment=True,
            download_name=f"{name}.stl",
            max_age=0,
        )
    return send_from_directory(
        directory(name), filename, as_attachment=filename != "diagnostics.png"
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050)
