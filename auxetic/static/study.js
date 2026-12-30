const $ = (id) => document.getElementById(id);
let name,
  version = 0;
export function setupStudy(report, key) {
  name = key;
  version++;
  $("tolerance").hidden = !report?.best;
  if (!report?.best) return;
  const rule =
    report.method === "NSGA-II"
      ? "ν ≤ " + report.target
      : "ν = " + report.target + " ± 0.05";
  $("widthRule").textContent =
    `Nominal width ${report.best.cell.width.toFixed(4)} mm · ${rule} · Minimum stiffness ${report.floor} · Minimum width ${report.minimum} mm`;
  check(false);
}
$("microns").onchange = () => check(false);
$("studyButton").onclick = () => check(true);
async function check(start) {
  const token = ++version;
  const url = "/width/" + name + "/" + $("microns").value;
  $("studyButton").disabled = true;
  $("widthCSV").hidden = $("studyOutput").hidden = true;
  $("studyStatus").textContent = start
    ? "Solving five geometries on two meshes, with extra refinement if needed…"
    : "Checking saved studies…";
  try {
    const response = await fetch(
      url,
      start
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: "{}",
          }
        : { cache: "no-store" },
    );
    if (token !== version) return;
    if (response.status === 204) {
      $("studyStatus").textContent = "Run a separate FEA check at each width.";
      return;
    }
    const study = await response.json();
    if (token !== version) return;
    if (!response.ok) throw Error(study.error || "Study unavailable");
    $("widthCSV").href = url + "?format=csv";
    $("widthCSV").hidden = $("studyOutput").hidden = false;
    render(study);
    if (start) document.dispatchEvent(new Event("study-saved"));
  } catch (error) {
    if (token === version) $("studyStatus").textContent = error.message;
  } finally {
    if (token === version) $("studyButton").disabled = false;
  }
}
function render(d) {
  const fmt = (v) => (v == null ? "—" : v.toFixed(4));
  const colors = d.rows.map((r) =>
    !r.converged ? "#786493" : r.status === "Pass" ? "#00796f" : "#b44c17",
  );
  const finest = d.rows.filter((r) => r.mesh_mm === 0.3).length;
  $("studyStatus").textContent =
    `${d.passed} of 5 passed · ${5 - d.passed - d.unresolved} outside limits · ${d.unresolved} unresolved · ${finest} required a third mesh`;
  $("studyRows").innerHTML = d.rows
    .map(
      (r, i) =>
        `<tr class="${i === 2 ? "selected" : ""}"><td>${fmt(r.width_mm)}</td><td>${fmt(r.ratio)}</td><td>${fmt(r.stiffness)}</td><td>${r.mesh_mm ?? "—"}</td><td style="color:${colors[i]}">${r.status}</td></tr>`,
    )
    .join("");
  const values = d.rows.map((r) => r.ratio).filter(Number.isFinite);
  const lo = Math.min(d.target - (d.upper_bound ? 0 : 0.05), ...values);
  const hi = Math.max(d.target + (d.upper_bound ? 0 : 0.05), ...values);
  const pad = Math.max(0.015, (hi - lo) * 0.12);
  const x = (i) => 57 + 82 * i,
    y = (v) => 182 - (160 * (v - lo + pad)) / (hi - lo + 2 * pad);
  const top = y(d.target + (d.upper_bound ? 0 : 0.05)),
    bottom = d.upper_bound ? 182 : y(d.target - 0.05);
  const ticks = [lo, (hi + lo) / 2, hi];
  $("widthGraph").innerHTML = `<g font-size="11" fill="#52677b">
 <text x="8" y="14">ν</text>
 <rect x="49" y="${top}" width="348" height="${bottom - top}" fill="#dff5ed"/>
 ${ticks.map((t) => `<path d="M49 ${y(t)}h348" stroke="#d2dde4"/><text x="43" y="${y(t) + 4}" text-anchor="end">${t.toFixed(3)}</text>`).join("")}
 <path d="M49 ${y(d.target)}h348" stroke="#00796f" stroke-dasharray="4 4"/>
 ${d.rows
   .map((r, i) => {
     const prev = d.rows[i - 1];
     const line =
       prev?.converged && r.converged
         ? `<path d="M${x(i - 1)} ${y(prev.ratio)}L${x(i)} ${y(r.ratio)}" stroke="#314e62" stroke-width="2"/>`
         : "";
     return (
       line +
       `<text x="${x(i)}" y="199" text-anchor="middle">${r.width_mm.toFixed(4)}</text>`
     );
   })
   .join("")}
 ${d.rows.map((r, i) => (r.ratio == null ? "" : `<circle cx="${x(i)}" cy="${y(r.ratio)}" r="${i === 2 ? 6 : 4}" fill="${r.converged ? colors[i] : "white"}" stroke="${colors[i]}" stroke-width="2"><title>${fmt(r.ratio)} · ${r.status}</title></circle>`)).join("")}
 <text x="220" y="221" text-anchor="middle">Link width (mm)</text></g>`;
}
