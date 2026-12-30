const $ = (id) => document.getElementById(id);

// Orthographic projection of the actual top-face nodal eigenvector.
// Depth sorting keeps the preview legible at steep tilt angles.
export function showMode(surface) {
  const scale = $("modeScale"),
    tilt = $("modeTilt");
  $("modePreview").hidden = !surface;
  scale.oninput = tilt.oninput = null;
  if (!surface) return;
  const { xy_mm: xy, triangles, normalized_xyz: u } = surface;
  const canvas = $("modeShape"),
    ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  const x = xy.map((p) => p[0]),
    y = xy.map((p) => p[1]);
  const cx = (Math.min(...x) + Math.max(...x)) / 2,
    cy = (Math.min(...y) + Math.max(...y)) / 2;
  const zoom =
    0.78 *
    Math.min(
      width / (Math.max(...x) - Math.min(...x)),
      height / (Math.max(...y) - Math.min(...y)),
    );
  const colors = triangles.map((t) => {
    const v = t.reduce((sum, i) => sum + Math.hypot(...u[i]), 0) / 3;
    return `rgb(${Math.round(4 + 229 * v)},${Math.round(111 + 18 * v)},${Math.round(113 - 82 * v)})`;
  });
  function draw() {
    const amp = (Number(scale.value) * height) / 1000;
    const angle = (Number(tilt.value) * Math.PI) / 180;
    const c = Math.cos(angle),
      s = Math.sin(angle);
    const points = xy.map(([x, y], i) => {
      const h = zoom * (y - cy) + amp * u[i][1],
        z = amp * u[i][2];
      return [
        width / 2 + zoom * (x - cx) + amp * u[i][0],
        height / 2 - h * c - z * s,
        z * c - h * s,
      ];
    });
    const depths = triangles.map(
      ([a, b, c]) => points[a][2] + points[b][2] + points[c][2],
    );
    const order = triangles
      .map((_, i) => i)
      .sort((a, b) => depths[a] - depths[b]);
    ctx.clearRect(0, 0, width, height);
    ctx.lineWidth = 0.8;
    for (const i of order) {
      const [a, b, c] = triangles[i].map((k) => points[k]);
      ctx.fillStyle = ctx.strokeStyle = colors[i];
      ctx.beginPath();
      ctx.moveTo(a[0], a[1]);
      ctx.lineTo(b[0], b[1]);
      ctx.lineTo(c[0], c[1]);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }
  scale.oninput = tilt.oninput = draw;
  draw();
}
