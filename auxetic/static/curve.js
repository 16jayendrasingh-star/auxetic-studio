import { modulus } from "./material.js";
const $ = (id) => document.getElementById(id);
let run, report, points, revision = 0;
function clearCurve() {
  revision++;
  points = null;
  $("curveStatus").textContent = "";
  $("curveCSV").removeAttribute("href");
  $("curveCSV").hidden = $("curveOutput").hidden = true;
}
$("percent").oninput = clearCurve;
export function setupCurve(data, name) {
  report = data;
  run = name;
  clearCurve();
  $("nonlinear").hidden = !data?.field;
}
$("solveCurve").onsubmit = async (e) => {
  e.preventDefault();
  if (!$("young").reportValidity()) return;
  clearCurve();
  const token = revision;
  $("curveButton").disabled = true;
  $("curveStatus").textContent = "Solving nonlinear equilibrium…";
  try {
    const response = await fetch("/curve/" + run, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ percent: Number($("percent").value) }),
    });
    const data = await response.json();
    if (token !== revision) return;
    if (!response.ok) throw Error(data.error || "Solver unavailable");
    points = data;
    render();
  } catch (error) {
    if (token === revision) $("curveStatus").textContent = error.message;
  } finally {
    $("curveButton").disabled = false;
  }
};
document.addEventListener("material-change", render);
function render() {
  if (!points) return;
  const e = modulus();
  if (!Number.isFinite(e)) {
    $("curveCSV").hidden = $("curveOutput").hidden = true;
    $("curveCSV").removeAttribute("href");
    $("curveStatus").textContent = "Enter a valid positive modulus.";
    return;
  }
  const scale = e * report.depth_mm;
  const ys = report.rings[0].map((p) => p[1]);
  const linearSlope =
    report.best.stiffness * scale * (Math.max(...ys) - Math.min(...ys));
  const end = points.at(-1).strain;
  const limit = Math.max(
    linearSlope * end,
    ...points.map((p) => scale * p.force_per_E_depth),
  );
  const x = (v) => 60 + (315 * v) / end,
    y = (v) => 173 - (145 * v) / limit;
  const line = points
    .map((p) => [x(p.strain), y(scale * p.force_per_E_depth)])
    .join(" ");
  $("curvePlot").innerHTML = `<g font-size="11" fill="#476074">
 <path stroke="#c8d7de" d="M60 28V173H375" fill="none"/>
 <text x="60" y="15">Force (N)</text><text x="54" y="31" text-anchor="end">${limit.toPrecision(3)}</text>
 <text x="52" y="186">0</text><text x="188" y="198">Axial strain</text><text x="375" y="189" text-anchor="end">${(end * 100).toFixed(1)}%</text>
 <path d="M60 173 L375 ${y(linearSlope * end)}" stroke="#83909d" stroke-width="2" stroke-dasharray="5 4"/>
 <polyline fill="none" stroke="#00796f" stroke-width="2.5" points="60,173 ${line}"/>
 ${points.map((p) => `<circle fill="#00796f" cx="${x(p.strain)}" cy="${y(scale * p.force_per_E_depth)}" r="3"/>`).join("")}</g>`;
  $("curveStatus").textContent =
    points.length +
    " converged steps · E = " +
    e +
    " MPa · Max relative residual " +
    Math.max(...points.map((p) => p.residual)).toExponential(1);
  $("curveRows").innerHTML = points
    .map(
      (p) =>
        `<tr><td>${(p.strain * 100).toFixed(1)}%</td><td>${(scale * p.force_per_E_depth).toFixed(3)} N</td><td>${p.ratio.toFixed(4)}</td><td>${p.iterations}</td></tr>`,
    )
    .join("");
  const csv = [
    "strain,E_MPa,depth_mm,force_N,linear_N,poisson,iterations,residual,imbalance",
    ...points.map((p) =>
      [
        p.strain,
        e,
        report.depth_mm,
        scale * p.force_per_E_depth,
        p.strain * linearSlope,
        p.ratio,
        p.iterations,
        p.residual,
        p.imbalance,
      ].join(","),
    ),
  ].join("\n");
  $("curveCSV").href = "data:text/csv;charset=utf-8," + encodeURIComponent(csv);
  $("curveCSV").hidden = $("curveOutput").hidden = false;
}
