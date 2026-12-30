import { setupCalibration } from "./calibration.js";
import {
  header,
  sample,
  parseGauge,
  analyzeGauge,
  exportGauge,
} from "./gauge.mjs";
const $ = (id) => document.getElementById(id);
const colors = ["#00796f", "#b44c17", "#395c93", "#824292", "#7a6408"];
let reference,
  run,
  groups,
  synthetic = false,
  token = 0,
  link;
const fmt = (v) => (v == null ? "—" : v.toFixed(4));

function guide(data) {
  const outer = data.rings[0];
  const [x, y] = [0, 1].map((i) => outer.map((p) => p[i]));
  const width = Math.max(...x) - Math.min(...x),
    height = Math.max(...y) - Math.min(...y);
  const scale = Math.min(222 / width, 156 / height);
  const left = 145 - (width * scale) / 2,
    top = 94 - (height * scale) / 2;
  const xmin = Math.min(...x),
    ymax = Math.max(...y);
  const path = data.rings
    .map(
      (r) =>
        "M" +
        r
          .map(([a, b]) =>
            [left + (a - xmin) * scale, top + (ymax - b) * scale].join(","),
          )
          .join(" ") +
        "Z",
    )
    .join("");
  $("gaugeMap").innerHTML =
    `<path fill="#8197a8" fill-rule="evenodd" d="${path}"/>
 <rect x="${left + 0.2 * scale * width}" y="${top + 0.2 * scale * height}" width="${width * 0.6 * scale}" height="${height * 0.6 * scale}" stroke="#00695d" stroke-width="2" stroke-dasharray="5 3" fill="#00aa8818"/>
 <path d="M27 94H5l6 -5M5 94l6 5 M263 94H285l-6 -5M285 94l-6 5" stroke="#193347" stroke-width="2" fill="none"/>
 <text x="145" y="196" text-anchor="middle" fill="#193347" font-size="11">Horizontal tension · Diagram not to scale</text>`;
  const cell = data.best.cell;
  $("specimen").textContent =
    `${run} · ${cell.family || "reentrant"} · ${width.toFixed(2)} × ${height.toFixed(2)} × ${data.depth_mm} mm · Link ${cell.width.toFixed(3)} mm · Angle ${cell.angle.toFixed(2)}° · Predicted ν ${fmt(reference)}`;
}

function plot(trials) {
  const points = trials.flatMap((t) => t.points);
  const end = Math.max(...points.map((p) => p.x));
  const values = [
    0,
    -end * reference,
    ...points.map((p) => p.y),
    ...trials.flatMap((t) => [
      t.intercept,
      t.intercept - t.points.at(-1).x * t.ratio,
    ]),
  ];
  const low = Math.min(...values),
    span = Math.max(...values) - low || 0.0001;
  const x = (v) => 74 + (340 * v) / end,
    y = (v) => 196 - (166 * (v - low)) / span;
  const parts = [
    '<g font-size="11" fill="#435b6b"><text x="74" y="14">Transverse strain (%)</text><text x="244" y="245" text-anchor="middle">Axial strain (%)</text>',
  ];
  for (let i = 0; i <= 4; i++) {
    const py = low + (span * i) / 4,
      px = (end * i) / 4;
    parts.push(
      `<path d="M74 ${y(py)}h340 M${x(px)} 30v166" stroke="#d8e4e8"/><text x="67" y="${y(py) + 3}" text-anchor="end">${(100 * py).toFixed(4)}</text><text x="${x(px)}" y="218" text-anchor="middle">${(100 * px).toFixed(3)}</text>`,
    );
  }
  for (const [i, t] of trials.entries()) {
    const color = colors[i % colors.length],
      last = t.points.at(-1).x;
    parts.push(
      `<path d="M74 ${y(t.intercept)} L${x(last)} ${y(t.intercept - last * t.ratio)}" stroke="${color}" stroke-width="2"/>`,
    );
    for (const p of t.points)
      parts.push(
        `<circle cx="${x(p.x)}" cy="${y(p.y)}" r="3.6" fill="${color}" stroke="white"><title>${t.id} · ${p.l} mm × ${p.w} mm</title></circle>`,
      );
  }
  parts.push(
    `<path d="M74 ${y(0)}L414 ${y(-end * reference)}" stroke="#142939" stroke-width="2" stroke-dasharray="6 5"/></g>`,
  );
  $("gaugePlot").innerHTML = parts.join("");
}
function hideResults() {
  $("gaugeResults").hidden = true;
  if (link) URL.revokeObjectURL(link);
  link = null;
  $("gaugeCSV").removeAttribute("href");
}
function clear() {
  ++token;
  groups = null;
  $("readings").value = "";
  $("clearGauge").hidden = true;
  $("gaugeStatus").textContent =
    "Readings stay in this browser tab. Export the comparison before switching designs or refreshing.";
  hideResults();
}
export function setupMeasurements(data, key) {
  clear();
  setupCalibration(data, key);
  $("measurements").hidden = !data?.best;
  if (!data?.best) return;
  reference = data.best.ratio;
  run = key;
  guide(data);
}
function refresh() {
  if (!groups) return;
  hideResults();
  try {
    const limit = $("fitLimit");
    if (!limit.checkValidity())
      throw Error("Set a fit limit from 0.01% to 1.00% in steps of 0.01%.");
    const result = analyzeGauge(groups, Number(limit.value));
    const { trials, ratio, sd } = result;
    $("sourceLabel").textContent = synthetic
      ? "Synthetic example · No physical measurements"
      : "Imported readings · " + $("readings").files[0].name;
    $("sourceLabel").classList.toggle("example", synthetic);
    const excluded = trials.reduce(
      (n, t) => n + t.all.length - t.points.length,
      0,
    );
    $("gaugeStatus").textContent =
      excluded +
      " readings outside the fit range. " +
      (result.percent > 0.1
        ? "The selected range extends beyond the 0.1% linear test. Check for curvature."
        : "");
    $("fitNu").textContent = fmt(ratio);
    $("referenceNu").textContent = fmt(reference);
    $("fitDifference").textContent = fmt(ratio - reference);
    $("fitSD").textContent = sd === null ? "Needs two trials" : fmt(sd);
    $("trialRows").replaceChildren();
    for (const [i, t] of trials.entries()) {
      const row = $("trialRows").insertRow();
      for (const v of [
        t.id,
        t.points.length + "/" + t.all.length,
        fmt(t.ratio),
        fmt(t.r2),
      ])
        row.insertCell().textContent = v;
      row.cells[0].style.color = colors[i % colors.length];
    }
    plot(trials);
    link = URL.createObjectURL(
      new Blob([exportGauge(result, run, reference, synthetic)], {
        type: "text/csv",
      }),
    );
    $("gaugeCSV").href = link;
    $("gaugeCSV").download =
      (synthetic ? "synthetic-" : "measured-") + run + ".csv";
    $("gaugeResults").hidden = false;
  } catch (e) {
    $("gaugeStatus").textContent = e.message;
  }
}
$("template").href =
  "data:text/csv;charset=utf-8," + encodeURIComponent(header + "\r\n");
$("synthetic").onclick = () => {
  clear();
  synthetic = true;
  $("fitLimit").value = "0.10";
  groups = parseGauge(sample);
  $("clearGauge").hidden = false;
  refresh();
};
$("readings").onchange = async () => {
  const current = ++token;
  const file = $("readings").files[0];
  if (!file) return clear();
  groups = null;
  hideResults();
  $("clearGauge").hidden = false;
  try {
    if (file.size > 1024 * 1024)
      throw Error("Use a CSV file no larger than 1 MiB.");
    const text = await file.text();
    if (token !== current) return;
    groups = parseGauge(text);
    synthetic =
      text.trim() === sample.trim() ||
      Array.from(groups.keys()).some((id) => /^synthetic/i.test(id));
    refresh();
  } catch (e) {
    if (current === token) $("gaugeStatus").textContent = e.message;
  }
};
$("clearGauge").onclick = clear;
$("fitLimit").oninput = refresh;
$("worksheetRows").innerHTML = (
  "<tr>" +
  "<td></td>".repeat(6) +
  "</tr>"
).repeat(12);
$("printGauge").onclick = () => {
  const open = $("gaugeGuide").open;
  $("gaugeGuide").open = true;
  document.body.classList.add("worksheet");
  window.addEventListener(
    "afterprint",
    () => {
      document.body.classList.remove("worksheet");
      $("gaugeGuide").open = open;
    },
    { once: true },
  );
  window.print();
};
