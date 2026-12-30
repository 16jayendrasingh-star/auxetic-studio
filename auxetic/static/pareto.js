const $ = (id) => document.getElementById(id);
const color = (t) => `hsl(${173 + t * 93} 68% 40%)`;
function axis(values, from, to) {
  const low = Math.min(...values),
    high = Math.max(...values);
  const pad = Math.max((high - low) * 0.08, Math.abs(high) * 0.01, 1e-6);
  const start = low - pad,
    span = high - low + 2 * pad;
  return {
    map: (v) => from + ((v - start) / span) * (to - from),
    ticks: Array.from({ length: 5 }, (_, i) => start + (i * span) / 4),
  };
}
export function frontier(report, name, load) {
  const rows = report.frontier || [];
  $("pareto").hidden = !rows.length;
  if (!rows.length) return;
  const base = name.split("~")[0],
    index = report.index || 0;
  const select = (i) => {
    if (i !== index) load(base + (i ? "~" + i : ""));
  };
  const volume = (r) => r.area_mm2 * report.depth_mm;
  const x = axis(rows.map(volume), 75, 569),
    y = axis(
      rows.map((r) => r.stiffness),
      205,
      17,
    );
  const ratios = rows.map((r) => r.ratio),
    lo = Math.min(...ratios),
    hi = Math.max(...ratios);
  const hue = (r) => color((r.ratio - lo) / (hi - lo || 1));
  $("frontTitle").textContent =
    `Pareto frontier · ${rows.length} refined design${rows.length === 1 ? "" : "s"}`;
  $("legend").innerHTML =
    `ν ${lo.toFixed(3)} <span class="spectrum"></span> ${hi.toFixed(3)}`;
  const plot = $("plot");
  plot.innerHTML = `<g font-size="12" fill="#516478" text-anchor="middle">
 ${x.ticks.map((t) => `<path stroke="#dfe7ed" d="M${x.map(t)} 17v188"/><text x="${x.map(t)}" y="223">${t.toFixed(1)}</text>`).join("")}
 ${y.ticks.map((t) => `<path stroke="#dfe7ed" d="M75 ${y.map(t)}h494"/><text x="46" y="${y.map(t) + 4}">${t.toFixed(4)}</text>`).join("")}
 <text x="320" y="248">Material volume (mm³)</text><text transform="translate(10,110) rotate(-90)">Normalized stiffness</text></g>`;
  for (const [i, r] of rows.entries()) {
    const p = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    const label = `Design ${i + 1} · ${volume(r).toFixed(1)} mm³ · stiffness ${r.stiffness.toFixed(4)} · ν ${r.ratio.toFixed(4)}`;
    for (const [k, v] of Object.entries({
      cx: x.map(volume(r)),
      cy: y.map(r.stiffness),
      r: 7,
      fill: hue(r),
      stroke: index === i ? "#102d41" : "white",
      "stroke-width": index === i ? 3 : 1,
      tabindex: 0,
      role: "button",
      "aria-label": label,
      "aria-pressed": i === index,
    }))
      p.setAttribute(k, v);
    p.innerHTML = `<title>${label}</title>`;
    p.onclick = () => select(i);
    p.onkeydown = (e) => {
      if (["Enter", " "].includes(e.key)) {
        e.preventDefault();
        select(i);
      }
    };
    plot.append(p);
  }
  const best = (key) =>
    rows.indexOf(rows.reduce((a, b) => (key(a) < key(b) ? a : b)));
  $("picks").replaceChildren();
  for (const [title, i] of [
    ["Least material", 0],
    ["Stiffest", best((r) => -r.stiffness)],
    ["Most auxetic", best((r) => r.ratio)],
  ]) {
    const button = document.createElement("button");
    button.textContent = title;
    button.onclick = () => select(i);
    button.setAttribute("aria-pressed", i === index);
    $("picks").append(button);
  }
  const r = rows[index];
  $("choice").textContent =
    `Design ${index + 1} of ${rows.length} · ${volume(r).toFixed(1)} mm³ · Stiffness ${r.stiffness.toFixed(4)} · ν ${r.ratio.toFixed(4)}`;
  $("previous").onclick = () => select((index + rows.length - 1) % rows.length);
  $("next").onclick = () => select((index + 1) % rows.length);
  $("inspect").onclick = () =>
    document.querySelector("main").scrollIntoView({ behavior: "smooth" });
  const csv = [
    "design,volume_mm3,normalized_stiffness,poisson_ratio,angle_deg,width_mm,depth_mm",
    ...rows.map((r, i) =>
      [
        i + 1,
        volume(r),
        r.stiffness,
        r.ratio,
        r.cell.angle,
        r.cell.width,
        report.depth_mm,
      ].join(","),
    ),
  ].join("\n");
  $("frontCSV").href = "data:text/csv;charset=utf-8," + encodeURIComponent(csv);
}
