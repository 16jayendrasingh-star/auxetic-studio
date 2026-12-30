import { paintField } from "./field.js";
import { materialLoad, modulus } from "./material.js";
document.addEventListener("material-change", draw);
const $ = (id) => document.getElementById(id);
let animation, viewRevision = 0;
function pause() {
  cancelAnimationFrame(animation);
  animation = null;
  $("play").textContent = "▶ Tensile cycle";
}
$("play").onclick = () => {
  if (animation) return pause();
  $("play").textContent = "Ⅱ Pause";
  const start = performance.now();
  function frame(now) {
    $("loadLevel").value = 50 - 50 * Math.cos(((now - start) * Math.PI) / 2000);
    draw();
    animation = requestAnimationFrame(frame);
  }
  animation = requestAnimationFrame(frame);
};
$("loadLevel").oninput = () => {
  pause();
  draw();
};
let field,
  fieldUrl,
  stress = false,
  inspecting = false;
const canvas = document.querySelector("#view canvas"),
  ctx = canvas.getContext("2d");
let angle,
  tilt,
  zoom,
  rings,
  depth,
  flat = false,
  drag;

export function display(data, name) {
  viewRevision++;
  pause();
  $("loadLevel").value = 100;
  inspecting = false;
  field = null;
  fieldUrl = data.field ? "/field/" + name : null;
  $("fea").hidden = !fieldUrl;
  $("scalePanel").hidden = true;
  $("fea").setAttribute("aria-pressed", false);
  $("hint").hidden = flat;
  $(flat ? "top" : "iso").setAttribute("aria-pressed", true);
  rings = data.rings;
  depth = data.depth_mm;
  $("empty").hidden = !!rings;
  $("empty").textContent = "No refined design available";
  draw();
}

function draw() {
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    dpr = devicePixelRatio;
  canvas.width = w * dpr;
  canvas.height = h * dpr;
  if (!rings) return;
  if (inspecting) {
    ctx.scale(dpr, dpr);
    const load = Number($("loadLevel").value) / 100;
    $("strain").value = (load * 0.1).toFixed(3) + "% axial strain";
    materialLoad(load);
    paintField(
      ctx,
      field,
      w,
      h,
      zoom,
      Number($("scale").value),
      stress,
      load,
      modulus(),
    );
    return;
  }
  const c = Math.cos(angle),
    s = Math.sin(angle);
  const projected = rings.map((r) =>
    r.map(([x, y]) => [x * c - y * s, -(x * s + y * c) * Math.cos(tilt)]),
  );
  const xs = projected[0].map((p) => p[0]),
    ys = projected[0].map((p) => p[1]);
  const dz = depth * Math.sin(tilt);
  const scale =
    zoom *
    Math.min(
      (0.82 * w) / (Math.max(...xs) - Math.min(...xs)),
      (0.8 * h) / (Math.max(...ys) - Math.min(...ys) + dz),
    );
  ctx.scale(dpr, dpr);
  ctx.translate(w / 2, h / 2 - 8);
  ctx.scale(scale, scale);
  ctx.translate(
    -(Math.max(...xs) + Math.min(...xs)) / 2,
    -(Math.max(...ys) + Math.min(...ys) + dz) / 2,
  );
  const face = new Path2D();
  ctx.fillStyle = "#09555e";
  for (const ring of projected) {
    face.moveTo(...ring[0]);
    for (let i = 1; i < ring.length; i++) {
      const [x, y] = ring[i],
        [a, b] = ring[i - 1];
      face.lineTo(x, y);
      if (dz) {
        ctx.beginPath();
        ctx.moveTo(a, b);
        ctx.lineTo(x, y);
        ctx.lineTo(x, y + dz);
        ctx.lineTo(a, b + dz);
        ctx.closePath();
        ctx.lineWidth = 0.5 / scale;
        ctx.strokeStyle = ctx.fillStyle;
        ctx.fill();
        ctx.stroke();
      }
    }
    face.closePath();
  }
  const gradient = ctx.createLinearGradient(
    0,
    Math.min(...ys),
    0,
    Math.max(...ys),
  );
  gradient.addColorStop(0, "#51d6c0");
  gradient.addColorStop(1, "#129d99");
  ctx.fillStyle = gradient;
  ctx.fill(face, "evenodd");
  ctx.strokeStyle = "#087b79";
  ctx.lineWidth = 0.7 / scale;
  ctx.stroke(face);
}
function reset(top = false) {
  viewRevision++;
  pause();
  materialLoad(1);
  inspecting = false;
  $("scalePanel").hidden = true;
  $("fea").setAttribute("aria-pressed", false);
  flat = top;
  angle = top ? 0 : -0.48;
  tilt = top ? 0 : 0.68;
  zoom = 1;
  $("iso").setAttribute("aria-pressed", !top);
  $("top").setAttribute("aria-pressed", top);
  $("hint").hidden = top;
  draw();
}
$("iso").onclick = () => reset();
$("top").onclick = () => reset(true);
$("reset").onclick = () => {
  if (inspecting) {
    zoom = 1;
    draw();
  } else reset(flat);
};
$("scale").oninput = () => {
  $("factor").value = $("scale").value + "×";
  draw();
};
function chooseField(showStress) {
  stress = showStress;
  $("motion").setAttribute("aria-pressed", !stress);
  $("stress").setAttribute("aria-pressed", stress);
  document.querySelector(".ramp").classList.toggle("stress", stress);
  draw();
}
$("motion").onclick = () => chooseField(false);
$("stress").onclick = () => chooseField(true);
$("fea").onclick = async () => {
  const url = fieldUrl, token = ++viewRevision;
  try {
    if (!field) {
      $("fea").disabled = true;
      const response = await fetch(url);
      if (!response.ok) throw Error("Field unavailable");
      const values = await response.json();
      if (token !== viewRevision) return;
      field = values;
    }
    reset(true);
    inspecting = true;
    $("scalePanel").hidden = false;
    $("top").setAttribute("aria-pressed", false);
    $("fea").setAttribute("aria-pressed", true);
    $("stress").hidden = !field.von_mises;
    chooseField(false);
  } catch {
    if (token !== viewRevision) return;
    $("status").textContent =
      "Could not load displacement data. Try the FEA plots.";
  } finally {
    $("fea").disabled = false;
  }
};
$("plus").onclick = () => {
  zoom = Math.min(4, zoom * 1.2);
  draw();
};
$("minus").onclick = () => {
  zoom = Math.max(0.35, zoom / 1.2);
  draw();
};
canvas.onpointerdown = (e) => {
  canvas.setPointerCapture(e.pointerId);
  drag = [e.clientX, e.clientY, angle, tilt];
};
canvas.onpointermove = (e) => {
  if (!drag || flat) return;
  angle = drag[2] + (e.clientX - drag[0]) * 0.01;
  tilt = Math.max(0, Math.min(1.4, drag[3] + (e.clientY - drag[1]) * 0.01));
  draw();
};
canvas.onlostpointercapture = () => (drag = null);
reset();
new ResizeObserver(draw).observe(canvas);
