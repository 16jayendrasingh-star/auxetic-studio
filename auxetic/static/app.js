import { frontier } from "./pareto.js";
import { showReview, clearReview } from "./verification.js";
import { audit } from "./audit.js";
import { setupMaterial } from "./material.js";
import { setupStudy } from "./study.js";
import { setupMeasurements } from "./measurements.js";
import "./sections.js";
import { setupCurve } from "./curve.js";
import { display } from "./viewer.js";
import { historyTable } from "./history.js";
let busy = false;
function restore(inputs) {
  $("family").value = inputs.family || "reentrant";
  $("modelTitle").textContent = $("family").selectedOptions[0].textContent;
  $("mode").value = inputs.robust_um
    ? "robust"
    : inputs.assisted
      ? "fast"
      : inputs.pareto
        ? "multi"
        : "single";
  if (inputs.robust_um) $("robustWidth").value = inputs.robust_um;
  for (const [key, value] of Object.entries(inputs))
    if (
      key !== "robust_um" &&
      key !== "pareto" &&
      key !== "family" &&
      key !== "assisted" &&
      !(key === "generations" && inputs.assisted)
    )
      form.elements[key].value = value;
  showTarget();
}
const $ = (id) => document.getElementById(id),
  form = $("params");
const showTarget = () => {
  const family = $("family").value;
  const original = family === "reentrant";
  $("mode").querySelector('[value="fast"]').disabled = !original;
  if (!original && $("mode").value === "fast") $("mode").value = "single";
  $("familyNote").hidden = original;
  $("familyNote").textContent =
    (family === "squares"
      ? "Alternating square plates joined by short flexible links."
      : "Circular hubs joined by alternating offset links.") +
    " ML is trained only on re-entrant cells.";
  const fast = $("mode").value === "fast";
  const robust = $("mode").value === "robust";
  $("robustLabel").hidden = $("robustHelp").hidden = !robust;
  form.elements.minimum.setCustomValidity(
    robust &&
      Number(form.elements.minimum.value) +
        Number($("robustWidth").value) / 1000 >
        1.6
      ? "Minimum plus variation must be at most 1.6 mm."
      : "",
  );
  $("fastHelp").hidden = !fast;
  form.elements.generations.closest("label").hidden = fast;
  form.elements.generations.disabled = fast;
  $("objective").textContent =
    $("mode").value === "multi"
      ? "Maximum ν (ν ≤ limit)"
      : "Target Poisson’s ratio";
  $("value").value = Number(form.elements.target.value).toFixed(2);
};
form.oninput = showTarget;
form.onreset = () => setTimeout(showTarget);
function chart(rows, target, multi = false) {
  $("chartTitle").textContent = multi
    ? "Least material area (mm²)"
    : $("mode").value === "robust"
      ? "Best worst-case error"
      : "Best search error";
  $("chart").setAttribute(
    "aria-label",
    $("chartTitle").textContent + " by generation",
  );
  let best = Infinity,
    points = [];
  rows.forEach((r, i) => {
    if (r.margin >= 0 && (!multi || r.ratio <= target))
      best = Math.min(
        best,
        multi ? r.area_mm2 : (r.worst_error ?? Math.abs(r.ratio - target)),
      );
    if ((i + 1) % 8 === 0 && isFinite(best)) points.push([(i + 1) / 8, best]);
  });
  const max = Math.max(0.06, ...points.map((p) => p[1])),
    y = (v) => 78 - (66 * v) / max;
  const coords = points.map(([g, v]) => [
    35 + (202 * (g - 1)) / Math.max(1, rows.length / 8 - 1),
    y(v),
  ]);
  $("chart").innerHTML = points.length
    ? `
    <g font-size="10" fill="#607486"><text y="15">${max.toFixed(2)}</text><text y="81">0</text>
    <text x="35" y="99">Gen 1</text><text x="236" text-anchor="end" y="99">Gen ${rows.length / 8}</text></g>
    <path d="M35 12V78H237" fill="none" stroke="#cedae2"/>
    <path d="M35 ${y(0.05)}H237" stroke="${multi ? "none" : "#d49839"}" stroke-dasharray="4 3"><title>Tolerance 0.05</title></path>
    <polyline points="${coords.join(" ")}" fill="none" stroke="#008979" stroke-width="2"/>
    ${coords.map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="3" fill="#008979"><title>${points[i][1].toFixed(5)}</title></circle>`).join("")}`
    : "";
}
function render(d, name) {
  setupMeasurements(d, name);
  setupStudy(d, name);
  setupCurve(d, name);
  const multi = d.method === "NSGA-II";
  frontier(d, name, load);
  display(d, name);
  setupMaterial(d, name);
  restore({
    family: d.family,
    pareto: multi,
    robust_um: d.robust_um,
    assisted: !!d.surrogate,
    target: d.target,
    minimum: d.minimum,
    depth: d.depth_mm,
    seed: d.seed,
    generations: d.generations,
  });
  const b = d.best;
  const accepted = d.verification.eligible;
  $("badge").textContent = accepted
    ? multi
      ? "Design " + ((d.index ?? 0) + 1)
      : d.robust_um
        ? "6 scenarios passed"
        : "Within target"
    : d.success
      ? "Check failed"
      : "No match";
  $("badge").className = accepted ? "" : "warn";
  $("status").textContent =
    (name === "demo" ? "Saved demo" : "Completed run") +
    " · " +
    d.evaluations +
    " evaluations · Seed " +
    d.seed +
    ". " +
    (accepted ? "Saved mesh results and STL checked." : d.verification.reason);
  if (b && !d.field)
    $("status").textContent += " Field missing or inconsistent. FEA, tensile and report downloads unavailable.";
  showReview(d, name);
  $("dims").textContent = b
    ? `3 × 3   ·   ${b.cell.angle.toFixed(2)}° design angle   ·   ${b.cell.width.toFixed(3)} mm links   ·   ${d.depth_mm} mm deep`
    : "—";
  const stats = [
    ["Predicted ν", b?.ratio.toFixed(4) ?? "—"],
    [multi ? "Maximum ν" : "Target ν", d.target.toFixed(2)],
    multi
      ? ["Volume", b ? (b.area_mm2 * d.depth_mm).toFixed(1) + " mm³" : "—"]
      : d.robust_um
        ? ["Worst error", b?.worst_error?.toFixed(5) ?? "Unresolved"]
        : ["Absolute error", b?.error.toFixed(4) ?? "—"],
    ["Relative density", b ? (100 * b.density).toFixed(1) + "%" : "—"],
    ["Normalized stiffness", b?.stiffness.toFixed(4) ?? "—"],
  ];
  $("stats").innerHTML = stats
    .map(([k, v]) => `<div class="row">${k}<b>${v}</b></div>`)
    .join("");
  chart(d.history, d.target, multi);
  audit(d);
  const base = "/file/" + name + "/";
  $("links").innerHTML =
    (multi && b
      ? '<button id="jump">Compare ' + d.frontier.length + " designs ↓</button>"
      : "") +
    (accepted
      ? `<a class="download" href="${base}sheet.stl">↓ &nbsp; Download STL</a>`
      : "") +
    (b
      ? `<a target="_blank" href="${base}diagnostics.png">View FEA plots ↗</a>`
      : "") +
    `<a href="${base}report.json">Download report</a>`;
  if ($("jump"))
    $("jump").onclick = () =>
      $("pareto").scrollIntoView({ behavior: "smooth" });
}
async function load(name, inputs) {
  if (busy) return;
  busy = true;
  $("fields").disabled = true;
  try {
    if (!name && !inputs) {
      name = await historyTable(null, load);
      if (!name) throw Error("Run optimization to create your first design.");
    }
    if (inputs) {
      const r = await fetch("/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(inputs),
      });
      if (!r.ok) {
        if (r.status === 409) throw Error("Solver busy. Try again shortly.");
        const message = await r.json().catch(() => ({}));
        throw Error(message.error || "Check the input limits.");
      }
      name = (await r.json()).name;
    }
    window.history.replaceState(null, "", "#" + name);
    if (inputs) {
      $("pareto").hidden = true;
      clearReview();
      $("checkJump").hidden = true;
      setupMaterial(null);
      setupStudy(null);
      setupMeasurements(null);
      setupCurve(null);
      $("audit").hidden = true;
      $("links").replaceChildren();
      $("stats").replaceChildren();
      $("chart").replaceChildren();
      $("badge").textContent = "Running";
      $("dims").textContent = "Previous preview · Waiting for refinement";
    }
    let seen = -1;
    for (;;) {
      const r = await fetch("/result/" + name, { cache: "no-store" });
      if (!r.ok)
        throw Error(
          name === "demo"
            ? "Run optimization to create a design."
            : "Run unavailable. Check the local solver.",
        );
      const data = await r.json();
      if (!data.running) {
        render(data, name);
        await historyTable(name.split("~")[0], load);
        break;
      }
      inputs = data.inputs;
      restore(inputs);
      $("badge").textContent = "Running";
      if (seen !== data.history.length) {
        seen = data.history.length;
        display(data, name);
        $("empty").textContent = "Searching for a feasible design…";
        $("dims").textContent = data.leader
          ? `Provisional · Search mesh ν = ${data.leader.ratio.toFixed(4)} · ${data.leader.cell.angle.toFixed(2)}° ribs`
          : "Waiting for a feasible candidate";
      }
      $("run").textContent =
        `Generation ${data.history.length / 8} / ${inputs.generations}`;
      $("status").textContent =
        data.history.length === 8 * inputs.generations
          ? "Refining finalists and checking export…"
          : `Generation ${data.history.length / 8} of ${inputs.generations} complete`;
      chart(data.history, inputs.target, inputs.pareto);
      if (inputs.assisted) {
        $("run").textContent = seen
          ? "Refining finalists…"
          : "Screening designs…";
        $("status").textContent = seen
          ? "Checking convergence and export."
          : "Ranking 2,048 designs and solving eight with FEA.";
      }
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
  } catch (e) {
    $("status").textContent = e.message;
    $("badge").textContent = "Idle";
  } finally {
    busy = false;
    $("run").textContent = "▶  Run optimization";
    $("fields").disabled = false;
  }
}
form.onsubmit = (e) => {
  e.preventDefault();
  load(null, {
    family: $("family").value,
    pareto: $("mode").value === "multi",
    assisted: $("mode").value === "fast",
    ...($("mode").value === "robust"
      ? { robust_um: Number($("robustWidth").value) }
      : {}),
    generations: 1,
    ...Object.fromEntries(
      [...new FormData(form)].map(([k, v]) => [k, Number(v)]),
    ),
  });
};
load();
