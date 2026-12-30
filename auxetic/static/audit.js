const $ = (id) => document.getElementById(id);
const fmt = (value) => (value == null ? "—" : value.toFixed(4));
const same = (a, b) =>
  a && a.cell.width === b.cell.width && a.cell.angle === b.cell.angle;

export function audit(report) {
  const model = report.surrogate;
  $("audit").hidden = !model;
  if (!model) return;
  const rows = $("auditRows");
  rows.replaceChildren();
  const errors = report.history.map((r) =>
    r.ratio == null ? null : Math.abs(r.predicted_ratio - r.ratio),
  );
  const valid = errors.filter((v) => v != null);
  const mean = valid.length
    ? valid.reduce((a, b) => a + b, 0) / valid.length
    : null;
  $("timing").textContent = report.search_seconds.toFixed(2) + " s search";
  $("auditText").textContent =
    `Trained on ${model.samples} designs · ${model.screened.toLocaleString()} screened · ${report.checks.length} refined. Mean absolute difference from coarse FEA was ${fmt(mean)}. Only refined results determine export.`;
  report.history.forEach((r, i) => {
    const fine = report.checks.find((c) => same(c, r));
    const selected = same(report.best, r);
    const state = selected
      ? report.success
        ? "Selected"
        : "Closest"
      : r.failure || fine?.failure
        ? "Solve failed"
        : r.margin < 0
          ? "Below stiffness floor"
          : !fine
            ? "Screened"
            : !fine.converged
              ? "Mesh check failed"
              : fine.margin < 0
                ? "Below stiffness floor"
                : "Refined";
    const row = rows.insertRow();
    row.classList.toggle("selected", !!selected);
    for (const v of [
      i + 1,
      r.cell.angle.toFixed(2) + "°",
      r.cell.width.toFixed(3) + " mm",
      fmt(r.predicted_ratio),
      fmt(r.ratio),
      fmt(errors[i]),
      fmt(fine?.ratio),
      state,
    ])
      row.insertCell().textContent = v;
  });
  $("chartTitle").textContent = "Model error by candidate";
  const max = Math.max(0.001, ...valid);
  const chart = $("chart");
  chart.setAttribute(
    "aria-label",
    "Absolute difference from coarse FEA by candidate",
  );
  chart.innerHTML = `<g font-size="10" fill="#547084"><text y="14">${fmt(max)}</text><text y="80">0</text><path d="M37 10V78H245" stroke="#c8d7dd" fill="none"/>
 ${errors.map((v, i) => `<rect x="${44 + 25 * i}" y="${78 - (68 * v) / max}" width="16" height="${(68 * v) / max}" rx="2" fill="#008979"><title>${fmt(v)}</title></rect><text x="${49 + 25 * i}" y="94">${i + 1}</text>`).join("")}</g>`;
}
