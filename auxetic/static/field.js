// Constant color per triangle from the mean nodal vertical displacement.
export function paintField(
  ctx,
  { xy, uv, triangles, von_mises },
  w,
  h,
  zoom,
  factor,
  stress,
  load,
  young,
) {
  factor *= load;
  const xs = xy.map((p) => p[0]),
    ys = xy.map((p) => p[1]);
  const midpoint = (values) => (Math.max(...values) + Math.min(...values)) / 2;
  const span = (values) => Math.max(...values) - Math.min(...values);
  const limit =
    (stress
      ? von_mises.reduce((peak, v) => Math.max(peak, v), 0)
      : Math.max(...uv.map((p) => Math.abs(p[1])))) || 1e-12;
  const scale = 0.74 * zoom * Math.min(w / span(xs), h / span(ys));
  const points = xy.map(([x, y], i) => [
    x + factor * uv[i][0],
    y + factor * uv[i][1],
  ]);
  ctx.translate(w / 2, h / 2 - 12);
  ctx.scale(scale, -scale);
  ctx.translate(-midpoint(xs), -midpoint(ys));
  ctx.lineWidth = 0.55 / scale;
  for (const [i, [a, b, c]] of triangles.entries()) {
    const v = (load * (uv[a][1] + uv[b][1] + uv[c][1])) / (3 * limit);
    ctx.fillStyle = ctx.strokeStyle = stress
      ? stressColor((load * von_mises[i]) / limit)
      : `hsl(${v < 0 ? 215 : 8} 76% ${95 - 50 * Math.abs(v)}%)`;
    ctx.beginPath();
    ctx.moveTo(...points[a]);
    ctx.lineTo(...points[b]);
    ctx.lineTo(...points[c]);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }
  if (stress && !Number.isFinite(young)) {
    document.getElementById("low").textContent = "0";
    document.getElementById("high").textContent = "—";
    document.getElementById("fieldDescription").textContent =
      "Relative stress only. Enter a valid modulus for MPa.";
    return;
  }
  document.getElementById("low").textContent = stress
    ? "0"
    : "−" + (1000 * limit).toFixed(2);
  document.getElementById("high").textContent =
    (stress ? "" : "+") + ((stress ? young : 1000) * limit).toFixed(3);
  document.getElementById("fieldDescription").textContent = stress
    ? "Von Mises (MPa) · Current peak " +
      (young * limit * load).toFixed(4) +
      " MPa. Fixed color scale at 0.1% strain. Peaks depend on mesh size."
    : "Vertical displacement (µm) · Fixed color scale at 0.1% strain. Magnification changes the drawing only.";
}

const stops = [
  [16, 41, 95],
  [0, 161, 184],
  [245, 219, 69],
  [211, 39, 28],
];
function stressColor(value) {
  const t = value * 3,
    i = Math.min(2, Math.floor(t));
  return (
    "rgb(" +
    stops[i]
      .map((c, k) => Math.round(c + (stops[i + 1][k] - c) * (t - i)))
      .join(",") +
    ")"
  );
}
