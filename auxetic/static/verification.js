import { setupNumerics } from "./numerics.js";
import { setupConvergence } from "./convergence.js";
const $ = (id) => document.getElementById(id);
let saved, badge, warning;
const form = $("params");
function snapshot() {
  return JSON.stringify([
    $("family").value,
    $("mode").value,
    $("mode").value === "robust" ? $("robustWidth").value : null,
    ...Array.from(form.querySelectorAll("input"))
      .filter((input) => !input.closest("label")?.hidden)
      .map((input) => input.valueAsNumber),
  ]);
}
function compareInputs() {
  const dirty = saved && saved !== snapshot();
  $("changed").hidden = !dirty;
  if (saved) {
    $("badge").textContent = dirty ? "Saved result" : badge;
    $("badge").classList.toggle("warn", !!dirty || warning);
  }
}
form.addEventListener("input", () => queueMicrotask(compareInputs));
form.addEventListener("reset", () => setTimeout(compareInputs));
export function clearReview() {
  setupNumerics(null);
  setupConvergence(null);
  saved = null;
  $("changed").hidden = $("verification").hidden = true;
}
export function showReview(data, name) {
  setupNumerics(data.best ? name : null);
  setupConvergence(data.best ? name : null);
  showScenarios(data);
  const check = data.verification;
  saved = snapshot();
  badge = $("badge").textContent;
  warning = $("badge").classList.contains("warn");
  compareInputs();
  $("verification").hidden = false;
  $("checkRun").textContent =
    (name === "demo" ? "Reference demo" : name) +
    " · " +
    data.method +
    " · Seed " +
    data.seed;
  $("checkTitle").textContent = check.eligible
    ? "Saved simulation and geometry checks passed"
    : check.reason;
  $("checkTitle").classList.toggle("issue", !check.eligible);
  const table = $("checks");
  table.replaceChildren();
  for (const row of check.rows) {
    const tr = table.insertRow();
    for (const value of [
      row.label,
      row.actual,
      row.required,
      row.passed ? "Pass" : "Review",
    ])
      tr.insertCell().textContent = value;
    tr.lastChild.className = row.passed ? "ok" : "issue";
  }
  $("checkTable").hidden = !check.rows.length;
  const meshes = $("meshRows");
  meshes.replaceChildren();
  for (const row of check.meshes || []) {
    const tr = meshes.insertRow();
    for (const v of [
      row.mesh_size + " mm",
      row.ratio.toFixed(6),
      row.stiffness.toFixed(6),
      row.imbalance.toExponential(2),
    ])
      tr.insertCell().textContent = v;
  }
  $("meshTable").hidden = !check.meshes;
  $("digestBlock").hidden = !check.stl_sha256;
  $("digest").textContent = check.stl_sha256 || "";
  $("digestLabel").textContent = data.stl?.sha256
    ? "SHA-256 of the current STL"
    : "Current STL SHA-256 · Original checksum unavailable for this older run";
  $("checkVersions").textContent = Object.entries(data.versions || {})
    .map(([k, v]) => k + " " + v)
    .join(" · ");
  $("checkJump").onclick = () => $("verification").scrollIntoView();
  $("checkJump").hidden = false;
}

function showScenarios(data) {
  const samples = data.best?.scenarios;
  $("robustResults").hidden = !samples;
  if (!samples) return;
  const rows = $("robustRows");
  rows.replaceChildren();
  const fmt = (v) => (v == null ? "—" : v.toFixed(5));
  const worst = data.best.worst_error;
  $("robustSummary").textContent =
    "Width ±" +
    data.robust_um / 1000 +
    " mm · Target " +
    data.target +
    " ± 0.05 · " +
    (worst == null
      ? "Unresolved scenarios"
      : "Worst absolute error " + fmt(worst));
  for (const r of samples) {
    const tr = rows.insertRow();
    const result = !r.converged
      ? "Unresolved"
      : r.cell.width < data.minimum
        ? "Width"
        : r.stiffness < data.floor
          ? "Stiffness"
          : r.error > 0.05 + 1e-12
            ? "Ratio"
            : "Pass";
    for (const v of [
      r.cell.rows + " × " + r.cell.columns,
      fmt(r.cell.width),
      r.mesh_size ?? "—",
      fmt(r.ratio),
      fmt(r.error),
      fmt(r.stiffness),
      result,
    ])
      tr.insertCell().textContent = v;
    if (r.error != null && r.error === worst) tr.className = "selected";
  }
}
