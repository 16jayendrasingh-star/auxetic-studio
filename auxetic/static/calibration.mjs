// All data stay in the tab. Grip motion and local gauge length are distinct.
import { parseGauge, analyzeGauge } from "./gauge.mjs";
import { uncertainty } from "./uncertainty.mjs";

export const header =
  "run,specimen,role,extension_mm,force_N,length_mm,width_mm";
const mean = (values) => values.reduce((s, v) => s + v, 0) / values.length;
const sum = (values) => values.reduce((s, v) => s + v, 0);
const limit = 0.001;

export function modelFor(report, run) {
  const span = (i) => {
    const xy = report.rings[0].map((p) => p[i]);
    return Math.max(...xy) - Math.min(...xy);
  };
  const length = span(0),
    height = span(1),
    depth = report.depth_mm;
  const stiffness = report.best.stiffness;
  if (
    ![length, height, depth, stiffness].every(
      (v) => Number.isFinite(v) && v > 0,
    ) ||
    !Number.isFinite(report.best.ratio)
  )
    throw Error("Missing nominal sheet properties.");
  return {
    run,
    cell: report.best.cell,
    length_mm: length,
    height_mm: height,
    depth_mm: depth,
    normalized_stiffness: stiffness,
    fea_nu: report.best.ratio,
    slope_per_MPa: (stiffness * height * depth) / length,
    mesh_mm: report.best.mesh_size,
    solver: report.solver,
    stl_sha256: report.stl?.sha256 ?? null,
    original_eligible: report.verification?.eligible ?? false,
  };
}

export function example(model) {
  const lines = [header];
  for (const [i, e] of [2450, 2550, 2400, 2600].entries()) {
    const id = "Synthetic-" + (i + 1),
      role = i < 2 ? "fit" : "holdout";
    for (let j = 0; j <= 6; j++) {
      const strain = j * 0.0002,
        extension = model.length_mm * strain;
      lines.push(
        [
          model.run,
          id,
          role,
          extension,
          extension * model.slope_per_MPa * e,
          10 * (1 + strain),
          8 * (1 - strain * (-0.47 - 0.02 * i)),
        ].join(","),
      );
    }
  }
  return lines.join("\r\n");
}

function numeric(text, line) {
  const n = Number(text);
  if (
    !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(text) ||
    !Number.isFinite(n)
  )
    throw Error("Invalid numeric reading on line " + line + ".");
  return n;
}

function parse(csv, model) {
  const lines = csv.trim().split(/\r\n?|\n/);
  if (lines.shift() !== header)
    throw Error("Use the calibration template with all seven columns.");
  const groups = new Map();
  const gauge = ["trial,length_mm,width_mm"];
  for (const [i, line] of lines.entries()) {
    if (!line.trim()) continue;
    const cols = line.split(",").map((v) => v.trim());
    const [run, id, role] = cols;
    if (cols.length !== 7)
      throw Error("Expected seven columns on line " + (i + 2) + ".");
    if (run !== model.run) throw Error("Run ID must match " + model.run + ".");
    if (!/^[a-z0-9][a-z0-9_.-]{0,39}$/i.test(id))
      throw Error("Use short alphanumeric specimen IDs with no spaces.");
    if (!["fit", "holdout"].includes(role))
      throw Error("Role must be fit or holdout.");
    const key = id.toLowerCase();
    if (!groups.has(key)) groups.set(key, { id, role, rows: [] });
    const group = groups.get(key);
    if (group.role !== role || group.id !== id)
      throw Error("Keep each specimen in one role with identical spelling.");
    const [extension, force, l, w] = cols
      .slice(3)
      .map((v) => numeric(v, i + 2));
    if (!group.rows.length && extension !== 0)
      throw Error(id + " must start at zero grip extension.");
    if (group.rows.length && extension < group.rows.at(-1).extension_mm)
      throw Error(id + " must have nondecreasing extension.");
    group.rows.push({
      extension_mm: extension,
      force_N: force,
      length_mm: l,
      width_mm: w,
    });
    gauge.push([id, l, w].join(","));
  }
  const gaugeGroups = parseGauge(gauge.join("\n"));
  for (const group of groups.values()) {
    const local = gaugeGroups.get(group.id);
    group.rows.forEach((r, i) => {
      r.grip_strain = r.extension_mm / model.length_mm;
      r.gauge_strain = local[i].x;
      r.transverse_strain = local[i].y;
      r.used = Math.max(r.grip_strain, r.gauge_strain) <= limit + 1e-12;
    });
  }
  return groups;
}

function specimen({ id, role, rows }, model) {
  const points = rows.filter((r) => r.used);
  if (new Set(points.map((p) => p.extension_mm)).size < 3)
    throw Error(
      id +
        " needs at least three distinct grip extensions within both 0.1% limits.",
    );
  const [fit] = analyzeGauge(
    new Map([
      [id, points.map((r) => ({ x: r.gauge_strain, y: r.transverse_strain }))],
    ]),
    0.1,
  ).trials;
  const mx = mean(points.map((p) => p.extension_mm)),
    my = mean(points.map((p) => p.force_N));
  const slope =
    sum(points.map((p) => (p.extension_mm - mx) * (p.force_N - my))) /
    sum(points.map((p) => (p.extension_mm - mx) ** 2));
  const intercept = my - slope * mx;
  const ss = sum(points.map((p) => (p.force_N - my) ** 2));
  const r2 =
    1 -
    sum(
      points.map((p) => (p.force_N - intercept - slope * p.extension_mm) ** 2),
    ) /
      ss;
  const equivalent = slope / model.slope_per_MPa;
  if (
    !(equivalent > 0) ||
    ![
      equivalent,
      fit.ratio,
      fit.intercept,
      fit.r2 ?? 0,
      slope,
      r2,
      intercept,
    ].every(Number.isFinite)
  )
    throw Error(
      id + " needs a finite positive force slope and usable gauge distances.",
    );
  return {
    id,
    role,
    used: points.length,
    excluded: rows.length - points.length,
    slope_N_per_mm: slope,
    force_intercept_N: intercept,
    force_r2: r2,
    equivalent_E_MPa: equivalent,
    nu: fit.ratio,
    gauge_r2: fit.r2,
    gauge_intercept: fit.intercept,
    nu_difference: fit.ratio - model.fea_nu,
    rows,
  };
}

export function calibrate(csv, model, baseline, synthetic = false) {
  if (!Number.isFinite(baseline) || baseline < 0.01 || baseline > 1e6)
    throw Error("Enter a valid baseline E in MPa.");
  const groups = parse(csv, model);
  const specimens = Array.from(groups.values(), (g) => specimen(g, model));
  const fit = specimens.filter((s) => s.role === "fit"),
    hold = specimens.filter((s) => s.role === "holdout");
  if (!fit.length) throw Error("At least one fit specimen is required.");
  const E = mean(fit.map((s) => s.equivalent_E_MPa));
  const slope = E * model.slope_per_MPa,
    original = baseline * model.slope_per_MPa;
  const sd =
    fit.length < 2
      ? null
      : Math.sqrt(
          sum(fit.map((s) => (s.equivalent_E_MPa - E) ** 2)) / (fit.length - 1),
        );
  for (const s of hold) {
    s.original_error_N_per_mm = original - s.slope_N_per_mm;
    s.fitted_error_N_per_mm = slope - s.slope_N_per_mm;
  }
  const mae = (key) => mean(hold.map((s) => Math.abs(s[key])));
  const result = {
    source:
      synthetic || specimens.some((s) => /^synthetic/i.test(s.id))
        ? "synthetic"
        : "imported-unverified",
    model,
    limit_strain: limit,
    baseline_E_MPa: baseline,
    baseline_slope_N_per_mm: original,
    fit_count: fit.length,
    fitted_E_MPa: E,
    fit_sd_MPa: sd,
    fitted_slope_N_per_mm: slope,
    holdout: hold.length
      ? {
          count: hold.length,
          baseline_slope_mae_N_per_mm: mae("original_error_N_per_mm"),
          fitted_slope_mae_N_per_mm: mae("fitted_error_N_per_mm"),
          nu_mae: mae("nu_difference"),
        }
      : null,
    uncertainty: uncertainty(fit, hold),
    specimens,
  };
  JSON.stringify(result, (_, v) => {
    if (typeof v === "number" && !Number.isFinite(v))
      throw Error("Numeric range exceeded. Check units.");
    return v;
  });
  return result;
}
