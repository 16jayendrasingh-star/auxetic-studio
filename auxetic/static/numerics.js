import { showMode } from "./mode-shape.js";
const $ = (id) => document.getElementById(id);
const mode = $("numericMode");
const status = $("numericStatus");
const run = $("numericRun");
const link = $("numericExport");
const plot = $("polarPlot");
const descriptions = {
  adaptive:
    "Refine the 20% of triangles with the largest stress recovery discrepancy. Require two successive changes within 0.02 in ν and 5% in stiffness.",
  benchmark:
    "Compare independent linear triangles with the quadratic solver. Both refinements and the finest pair must meet the 0.02 ν and 5% stiffness limits. This check uses more memory.",
  solid:
    "3D isotropic extension at 0.1% strain and the saved depth. Base ν = 0.35. The solid mesh can require several GB of memory.",
  buckling:
    "Ideal 3D linear buckling under compression. Base ν = 0.35. Eigenvalues extrapolate the elastic response and cannot establish failure or safe loads. Allow several minutes.",
  periodic:
    "Ideal repeating material without grips. These bulk properties can differ from the finite sheet. All moduli are normalized by base E.",
};
const fmt = (n) => (n == null ? "—" : n.toFixed(5));
const pct = (n) => (n == null ? "—" : (100 * n).toFixed(2) + "%");
let version = 0;

export function setupNumerics(name) {
  const token = ++version;
  const results = {};
  $("numerics").hidden = !name;
  mode.disabled = run.disabled = false;
  function show() {
    if (link.hasAttribute("href")) URL.revokeObjectURL(link.href);
    link.removeAttribute("href");
    status.textContent = "";
    status.classList.remove("issue");
    $("numericHelp").textContent = descriptions[mode.value];
    const data = results[mode.value];
    link.hidden = $("numericOutput").hidden = !data;
    showMode(null);
    if (!data) return;
    render(data[mode.value]);
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
    );
    link.download = name + "-" + mode.value + ".json";
  }
  mode.onchange = show;
  run.onclick = async () => {
    mode.disabled = run.disabled = true;
    delete results[mode.value];
    show();
    status.textContent = "Solving the saved geometry…";
    try {
      const response = await fetch("/numerics/" + name + "/" + mode.value, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      if (!response.headers.get("content-type")?.includes("application/json"))
        throw Error("Analysis unavailable. Check the dashboard server.");
      const data = await response.json();
      if (version !== token) return;
      if (!response.ok) throw Error(data.error || "Solve failed");
      results[mode.value] = data;
      show();
    } catch (error) {
      if (version !== token) return;
      status.classList.add("issue");
      status.textContent = error.message;
    } finally {
      if (version === token) mode.disabled = run.disabled = false;
    }
  };
  show();
}

function table(headings, rows) {
  const head = $("numericHead");
  const body = $("numericRows");
  head.replaceChildren();
  body.replaceChildren();
  for (const title of headings) {
    const th = document.createElement("th");
    th.textContent = title;
    head.append(th);
  }
  for (const values of rows) {
    const tr = body.insertRow();
    for (const v of values) tr.insertCell().textContent = v;
  }
}

function render(d) {
  const note = $("numericNote");
  plot.style.display = "none";
  status.classList.toggle("issue", !(d.converged ?? d.agreement));
  if (mode.value === "solid") {
    status.textContent = d.converged
      ? "Solid mesh changes within limits"
      : "Solid mesh changes unresolved";
    table(
      [
        "Mesh (mm)",
        "Depth order",
        "Prisms",
        "Apparent ν",
        "E sheet / E base",
        "Force / E (N/MPa)",
        "Work error",
      ],
      d.meshes.map((r) => [
        r.mesh_mm,
        r.depth_order,
        r.prisms,
        fmt(r.ratio),
        fmt(r.stiffness),
        fmt(r.force_per_MPa_N),
        r.work_error.toExponential(2),
      ]),
    );
    note.textContent =
      "Depth " +
      d.depth_mm +
      " mm · Thickness-averaged gauge · |Δν| " +
      fmt(d.ratio_change) +
      " (limit 0.02) · Stiffness change " +
      pct(d.stiffness_change) +
      " (limit 5%). Multiply force / E by base E in MPa for newtons.";
  } else if (mode.value === "buckling") {
    status.textContent = d.converged
      ? "First compression mode within mesh limits"
      : "Unresolved first compression mode";
    table(
      [
        "Mesh (mm)",
        "Depth order",
        "Midplane symmetry",
        "Critical strain",
        "Critical force / E (N/MPa)",
        "Eigen residual",
      ],
      d.meshes.flatMap((r) =>
        r.modes.map((m) => [
          r.mesh_mm,
          r.depth_order,
          m.symmetry + (m.symmetry === r.first.symmetry ? " · first" : ""),
          pct(m.strain),
          fmt(m.force_per_MPa_N),
          m.eigen_residual.toExponential(2),
        ]),
      ),
    );
    note.textContent =
      "Depth " +
      d.depth_mm +
      " mm · First-mode changes in force " +
      pct(d.force_change) +
      " and strain " +
      pct(d.strain_change) +
      " (limit 5% each) · " +
      (d.same_symmetry ? "Same symmetry" : "Symmetry changed") +
      ". Perfect specimen with restrained grips. Large strain estimates can fall outside linear theory. Imperfections and post-buckling are excluded.";
    showMode(d.meshes[1].surface);
  } else if (mode.value === "adaptive") {
    status.textContent =
      (d.converged ? "Stable · " : "Unresolved · ") + d.reason;
    table(
      [
        "Triangles",
        "ν",
        "Stiffness",
        "|Δν|",
        "Stiffness change",
        "Recovery norm",
      ],
      d.steps.map((r) => [
        r.elements,
        fmt(r.ratio),
        fmt(r.stiffness),
        fmt(r.ratio_change),
        pct(r.stiffness_change),
        r.recovery_norm.toExponential(3),
      ]),
    );
    note.textContent =
      "The recovery norm guides refinement. It gives no error bound for ν or peak stress.";
  } else if (mode.value === "benchmark") {
    status.textContent = d.agreement
      ? "All comparisons within limits"
      : "Unresolved comparisons";
    table(
      ["Comparison", "|Δν|", "Stiffness change", "Agreement"],
      ["Linear refinement", "Quadratic refinement", "Finest pair"].map(
        (s, i) => {
          const r =
            d.checks[
              ["linear_refinement", "quadratic_refinement", "between_methods"][
                i
              ]
            ];
          return [
            s,
            fmt(r.ratio_change),
            pct(r.stiffness_change),
            r.converged ? "Yes" : "Unresolved",
          ];
        },
      ),
    );
    note.textContent =
      "Finest ν · Linear " +
      fmt(d.linear.at(-1).ratio) +
      " · Quadratic " +
      fmt(d.quadratic.at(-1).ratio) +
      " · Maximum linear energy error " +
      Math.max(...d.linear.map((r) => r.work_error)).toExponential(2);
  } else {
    status.textContent = d.converged
      ? "Periodic mesh changes within limits"
      : "Periodic mesh changes unresolved";
    table(
      ["Mesh (mm)", "Ex", "Ey", "Gxy", "νxy", "νyx"],
      d.meshes.map((r) => [
        r.mesh_mm,
        ...[r.Ex, r.Ey, r.Gxy, r.nu_xy, r.nu_yx].map(fmt),
      ]),
    );
    const fine = d.meshes[1];
    polar(fine.directions);
    note.textContent =
      "Directional E on the fine mesh · Sampled maximum / minimum " +
      fine.sampled_anisotropy.toFixed(2) +
      " · 5° steps. Mesh checks cover Ex, Ey and Gxy (5%) and both axial ν values (0.02).";
  }
}

function polar(samples) {
  const max = Math.max(...samples.map((d) => d.E));
  const points = [...samples, ...samples].map((d, i) => {
    const angle = (Math.PI * i) / samples.length;
    const radius = (93 * d.E) / max;
    return [radius * Math.cos(angle), -radius * Math.sin(angle)].join(",");
  });
  plot.style.display = "block";
  plot.innerHTML = `<g fill="none" stroke="#cedce2">
    <circle r="93"/><circle r="46.5"/><path d="M-93 0H93 M0 -93V93"/>
    <polygon points="${points.join(" ")}" stroke="#007365" stroke-width="2" fill="#00736522"/>
    </g><g font-size="10" text-anchor="middle" fill="#52677b">
    <text y="-101">90° · y</text><text x="116" y="3">0° · x</text>
    <text y="110">Outer ring E = ${fmt(max)}</text></g>`;
}
