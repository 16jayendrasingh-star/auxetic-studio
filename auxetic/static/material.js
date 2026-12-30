import { setupElastic } from "./elastic.js";
const $ = (id) => document.getElementById(id);
const presets = await (await fetch("/static/materials.json")).json();
let current,
  run,
  load = 1;
for (const name of [...Object.keys(presets), "Custom"])
  $("material").add(new Option(name, name));
export function modulus() {
  return $("young").checkValidity() ? Number($("young").value) : NaN;
}
export function materialLoad(fraction) {
  load = fraction;
  if (!current?.best) return;
  const young = modulus();
  const eff = young * current.best.stiffness;
  const ys = current.rings[0].map((p) => p[1]);
  const height = Math.max(...ys) - Math.min(...ys);
  $("effective").textContent = eff.toFixed(2) + " MPa";
  $("reaction").textContent =
    (eff * 0.001 * load * height * current.depth_mm).toFixed(3) + " N";
  $("loadCaption").textContent =
    "Axial force at " + (load * 0.1).toFixed(3) + "%";
}
export function setupMaterial(data, name) {
  setupElastic(data?.best ? name : null);
  current = data;
  run = name;
  $("materialPanel").hidden = !data?.best;
  $("bundle").hidden = !!data?.success && !data?.verification?.eligible;
  $("pdf").hidden = $("bundle").hidden;
  if (data?.best) update();
}
function update() {
  const profile = presets[$("material").value];
  $("young").readOnly = !!profile;
  if (profile) $("young").value = profile.E;
  $("datasheet").hidden = !profile;
  if (profile) $("datasheet").href = profile.url;
  const valid = $("young").checkValidity();
  $("materialValues").hidden = !valid;
  if (!valid) {
    $("curveCSV").hidden = $("curveOutput").hidden = true;
    $("curveStatus").textContent = "Enter a valid positive modulus.";
    return;
  }
  if ($("curveStatus").textContent === "Enter a valid positive modulus.")
    $("curveStatus").textContent = "";
  materialLoad(1);
  $("pdf").href =
    "/pdf/" +
    run +
    "?" +
    new URLSearchParams({ material: $("material").value, E: modulus() });
  $("bundle").href = "/bundle/" + run + new URL($("pdf").href).search;
  document.dispatchEvent(new Event("material-change"));
}
$("material").onchange = update;
$("young").oninput = update;
