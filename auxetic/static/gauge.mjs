// Browser-only analysis. Each trial starts with its own unloaded gauge lengths.
export const header = "trial,length_mm,width_mm";
export const sample = `${header}
Synthetic-A,20,15
Synthetic-A,20.004,15.00145
Synthetic-A,20.008,15.00296
Synthetic-A,20.012,15.00429
Synthetic-A,20.016,15.00582
Synthetic-A,20.020,15.00720
Synthetic-B,20,15
Synthetic-B,20.004,15.00159
Synthetic-B,20.008,15.00310
Synthetic-B,20.012,15.00478
Synthetic-B,20.016,15.00625
Synthetic-B,20.020,15.00785`;

function field(value, line) {
  const text = value.trim();
  if (text.startsWith('"') && text.endsWith('"'))
    return text.slice(1, -1).trim();
  if (text.includes('"'))
    throw Error("Check quotation marks on line " + line + ".");
  return text;
}
function length(value, line) {
  const decimal = /^\+?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i;
  const n = Number(value);
  if (!decimal.test(value) || !Number.isFinite(n) || n <= 0)
    throw Error("Line " + line + " needs positive gauge distances in mm.");
  return n;
}
export function parseGauge(csv) {
  const groups = new Map();
  const lines = csv.trim().split(/\r\n?|\n/);
  const columns = lines
    .shift()
    .split(",")
    .map((v) => field(v, 1).toLowerCase());
  const single = columns.join(",") === "length_mm,width_mm";
  if (!single && columns.join(",") !== header)
    throw Error("Use the column names in the CSV template, in the same order.");
  let count = 0;
  for (const [i, text] of lines.entries()) {
    if (!text.trim()) continue;
    const line = i + 2;
    const fields = text.split(",").map((v) => field(v, line));
    if (fields.length !== columns.length)
      throw Error("Check the column count on line " + line + ".");
    const id = single ? "Trial-1" : fields.shift();
    if (!/^[a-z0-9][a-z0-9 _.\-]{0,39}$/i.test(id))
      throw Error(
        "Use a short trial ID starting with a letter or number on line " +
          line +
          ".",
      );
    if (!groups.has(id)) groups.set(id, []);
    if (groups.size > 20 || ++count > 5000)
      throw Error("Use at most 20 trials and 5,000 readings.");
    const rows = groups.get(id);
    const [l, w] = fields.map((v) => length(v, line));
    if (rows.length && l < rows.at(-1).l)
      throw Error(
        "Axial distance decreased on line " +
          line +
          ". Use a separate trial for each loading sequence.",
      );
    const x = rows.length ? (l - rows[0].l) / rows[0].l : 0;
    const y = rows.length ? (w - rows[0].w) / rows[0].w : 0;
    if (!Number.isFinite(x + y) || Math.abs(y) > 1)
      throw Error("Check the units and unloaded reading on line " + line + ".");
    rows.push({ l, w, x, y });
  }
  if (!count)
    throw Error(
      "Add readings below the header, starting with the unloaded specimen.",
    );
  return groups;
}

const mean = (values) => values.reduce((sum, v) => sum + v, 0) / values.length;
function fit(id, all, limit) {
  const points = all.filter((p) => p.x <= limit + 1e-12);
  if (new Set(points.map((p) => p.x)).size < 3)
    throw Error(
      id +
        " needs at least three distinct axial distances within the fit range, including the unloaded reading.",
    );
  const mx = mean(points.map((p) => p.x)),
    my = mean(points.map((p) => p.y));
  const xx = mean(points.map((p) => (p.x - mx) ** 2));
  const xy = mean(points.map((p) => (p.x - mx) * (p.y - my)));
  const ratio = -xy / xx,
    intercept = my + ratio * mx;
  const mse = mean(points.map((p) => (p.y - intercept + ratio * p.x) ** 2));
  const variance = mean(points.map((p) => (p.y - my) ** 2));
  return {
    id,
    points,
    all,
    ratio,
    intercept,
    r2: variance ? 1 - mse / variance : null,
  };
}
export function analyzeGauge(groups, percent) {
  if (!Number.isFinite(percent) || percent < 0.01 || percent > 1)
    throw Error("Choose an upper strain limit between 0.01% and 1%.");
  const trials = Array.from(groups, ([id, rows]) =>
    fit(id, rows, percent / 100),
  );
  const ratio = mean(trials.map((t) => t.ratio));
  const sd =
    trials.length > 1
      ? Math.sqrt(
          trials.reduce((s, t) => s + (t.ratio - ratio) ** 2, 0) /
            (trials.length - 1),
        )
      : null;
  return { trials, ratio, sd, percent };
}

export function exportGauge(result, run, reference, synthetic) {
  const lines = [
    "source,run,trial,length_mm,width_mm,axial_strain,transverse_strain,fit_limit_percent,used,trial_nu,intercept,r_squared,mean_nu,sample_sd,fea_nu,mean_minus_fea,residual_from_fea",
  ];
  for (const t of result.trials)
    for (const [i, p] of t.all.entries()) {
      lines.push(
        [
          synthetic ? "synthetic" : "imported",
          run,
          t.id,
          p.l,
          p.w,
          p.x,
          p.y,
          result.percent,
          i < t.points.length,
          t.ratio,
          t.intercept,
          t.r2,
          result.ratio,
          result.sd,
          reference,
          result.ratio - reference,
          p.y + reference * p.x,
        ].join(","),
      );
    }
  return lines.join("\r\n");
}
