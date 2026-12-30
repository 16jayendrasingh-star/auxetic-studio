import { header, example, calibrate, modelFor } from "./calibration.mjs";

const $ = (id) => document.getElementById(id);
const file = $("calFile"),
  base = $("calBase"),
  message = $("calMessage"),
  link = $("calExport");
const fmt = (v, n = 4) => (v == null ? "—" : v.toFixed(n));
let version = 0,
  model,
  csv,
  synthetic;

function hide() {
  if (link.hasAttribute("href")) URL.revokeObjectURL(link.href);
  link.removeAttribute("href");
  link.hidden = $("calResults").hidden = true;
  $("calRows").replaceChildren();
  $("calIntervals").replaceChildren();
  $("calInfluence").textContent = "";
  for (const id of ["calE", "calSD", "calSlope", "calComparison"])
    $(id).textContent = "";
  message.classList.remove("issue");
}

function clear() {
  ++version;
  csv = null;
  synthetic = false;
  file.value = "";
  $("calNotes").value = "";
  hide();
  $("calClear").hidden = true;
  message.textContent =
    "Local analysis only. Export before changing designs or refreshing.";
}

export function setupCalibration(data, key) {
  clear();
  model = null;
  if (!data?.best) return;
  try {
    model = modelFor(data, key);
    $("calRun").textContent =
      "Use run ID " +
      key +
      " in every row. The saved grip span is " +
      fmt(model.length_mm) +
      " mm. Maximum extension " +
      fmt(model.length_mm * 0.001, 6) +
      " mm.";
    $("calibration").hidden = false;
  } catch {
    $("calibration").hidden = true;
  }
}

function showUncertainty(u) {
  const range = (pair, digits) => {
    const labels = pair.map((x) => fmt(x, digits));
    return labels[0] === labels[1]
      ? "Below display precision"
      : labels.join(" to ");
  };
  for (const [name, stats, digits] of [
    ["Equivalent E (MPa)", u.fitted_E_MPa, 2],
    ["Holdout ν (observed − FEA)", u.holdout_observed_minus_fea_nu, 4],
    [
      "Holdout absolute slope error reduction (N/mm)",
      u.holdout_absolute_error_reduction_N_per_mm,
      3,
    ],
  ]) {
    if (!stats) continue;
    const interval = stats.ci95
      ? range(stats.ci95, digits)
      : stats.n === 1
        ? "Only one specimen"
        : "No measurable variation";
    const row = $("calIntervals").insertRow();
    for (const value of [name, stats.n, fmt(stats.mean, digits), interval])
      row.insertCell().textContent = value;
  }
  const pair = u.leave_one_fit_out_E_MPa;
  if (pair)
    $("calInfluence").textContent =
      "Fitted E when omitting one fit specimen at a time (MPa) · " +
      (pair[0] === pair[1] ? fmt(pair[0], 2) : range(pair, 2));
}

function refresh() {
  hide();
  if (!csv) return;
  try {
    const d = calibrate(csv, model, base.valueAsNumber, synthetic);
    d.test_notes = $("calNotes").value.trim();
    const demo = d.source === "synthetic",
      hold = d.holdout;
    const excluded = d.specimens.reduce((n, s) => n + s.excluded, 0);
    message.classList.toggle("issue", demo);
    message.textContent =
      (demo
        ? "Synthetic example · No physical evidence"
        : "Imported readings · Origin unverified") +
      " · " +
      d.fit_count +
      " fit · " +
      (hold?.count ?? 0) +
      " holdout · " +
      excluded +
      " excluded readings";
    $("calE").textContent = fmt(d.fitted_E_MPa, 2) + " MPa";
    $("calSD").textContent =
      d.fit_sd_MPa == null
        ? "Needs two fit specimens"
        : fmt(d.fit_sd_MPa, 2) + " MPa";
    $("calSlope").textContent = fmt(d.fitted_slope_N_per_mm, 3) + " N/mm";
    $("calComparison").textContent = hold
      ? "Holdout mean absolute slope error · Baseline " +
        fmt(hold.baseline_slope_mae_N_per_mm, 3) +
        " N/mm · Fitted " +
        fmt(hold.fitted_slope_mae_N_per_mm, 3) +
        " N/mm · Mean absolute ν error " +
        fmt(hold.nu_mae) +
        (hold.count === 1 ? " · Only one holdout specimen." : "")
      : "Fit only. No independent holdout specimens were provided.";
    showUncertainty(d.uncertainty);
    for (const s of d.specimens) {
      const tr = $("calRows").insertRow();
      for (const v of [
        s.id,
        s.role,
        s.used + "/" + s.rows.length,
        fmt(s.slope_N_per_mm, 3),
        fmt(s.force_r2),
        fmt(s.fitted_error_N_per_mm, 3),
        fmt(s.nu),
        fmt(s.gauge_r2),
        fmt(s.nu_difference),
      ])
        tr.insertCell().textContent = v;
    }
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }),
    );
    link.download = d.source + "-" + model.run + "-calibration.json";
    link.hidden = $("calResults").hidden = false;
  } catch (e) {
    message.textContent = e.message;
    message.classList.add("issue");
  }
}
$("calTemplate").href =
  "data:text/csv;charset=utf-8," + encodeURIComponent(header + "\r\n");
$("calClear").onclick = clear;
base.oninput = refresh;
$("calNotes").oninput = refresh;
$("calExample").onclick = () => {
  clear();
  synthetic = true;
  csv = example(model);
  $("calClear").hidden = false;
  refresh();
};
file.onchange = async () => {
  const f = file.files[0];
  if (!f) return clear();
  const token = ++version;
  hide();
  csv = null;
  $("calClear").hidden = false;
  try {
    if (f.size > 1024 * 1024)
      throw Error("Use a CSV file no larger than 1 MiB.");
    const text = await f.text();
    if (token !== version) return;
    if (!text.trim()) throw Error("Add specimen readings to the CSV.");
    csv = text;
    synthetic = /synthetic/i.test(f.name);
    refresh();
  } catch (e) {
    if (token === version) message.textContent = e.message;
  }
};
