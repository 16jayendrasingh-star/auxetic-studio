const $ = (id) => document.getElementById(id);
const form = $("materialForm"),
  model = $("elasticModel"),
  button = $("materialSolve");
const status = $("elasticStatus"),
  link = $("materialJSON");
let run,
  profiles,
  version = 0;

function clear() {
  version++;
  if (link.hasAttribute("href")) URL.revokeObjectURL(link.href);
  link.removeAttribute("href");
  link.hidden = $("elasticOutput").hidden = true;
  status.textContent = "";
  status.classList.remove("issue");
}

export function setupElastic(name) {
  run = name;
  clear();
}

function selectModel() {
  clear();
  const values = profiles[model.value],
    iso = model.value === "isotropic";
  $("materialSource").hidden = !values;
  for (const key of ["degrees", "E1", "E2", "G12", "nu12"]) {
    const input = form.elements[key];
    input.closest("label").hidden = input.disabled =
      iso && !["E1", "nu12"].includes(key);
    input.readOnly = !!values && key !== "degrees";
    if (input.readOnly) input.value = values[key];
  }
}

fetch("/material-profiles")
  .then((r) => r.json())
  .then((data) => {
    profiles = data.profiles;
    $("materialPaper").href = data.source;
    selectModel();
    button.disabled = false;
  })
  .catch(() => {
    status.textContent = "Material profiles unavailable. Reload to retry.";
  });

form.oninput = clear;
model.onchange = () => {
  if (profiles) selectModel();
};
form.onsubmit = async (event) => {
  event.preventDefault();
  if (!run || !profiles || button.disabled) return;
  clear();
  const token = version,
    config = { profile: model.value };
  for (const [key, value] of new FormData(form))
    if (!form.elements[key].readOnly) config[key] = Number(value);
  status.textContent = "Solving the 0.45 and 0.30 mm meshes…";
  button.disabled = true;
  try {
    const r = await fetch("/material-study/" + run, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    });
    if (!r.headers.get("content-type")?.includes("application/json"))
      throw Error("Material study unavailable.");
    const d = await r.json();
    if (token !== version) return;
    if (!r.ok) throw Error(d.error || "Material study failed.");
    const rows = $("elasticRows");
    rows.replaceChildren();
    for (const a of d.meshes) {
      const tr = rows.insertRow();
      for (const value of [
        a.mesh_mm,
        a.ratio.toFixed(5),
        a.modulus_MPa.toFixed(3),
        a.force_N.toFixed(4),
        a.imbalance.toExponential(2),
        a.work_error.toExponential(2),
      ])
        tr.insertCell().textContent = value;
    }
    const rule = d.upper_bound
      ? "ν ≤ " + d.target + " and negative"
      : "ν = " + d.target + " ± 0.05";
    status.textContent = !d.converged
      ? "Unresolved mesh change · No target verdict"
      : "Meshes agree · Fine-mesh ν " +
        (d.within_ratio_limit ? "within" : "outside") +
        " ratio limit (" +
        rule +
        ")";
    status.classList.toggle("issue", !d.within_ratio_limit);
    $("elasticDetails").textContent =
      "Derived ν₂₁ " +
      d.properties.nu21.toFixed(5) +
      " · Mesh changes |Δν| " +
      d.ratio_change.toFixed(5) +
      " (limit 0.02), modulus " +
      (100 * d.modulus_change).toFixed(2) +
      "% (limit 5%) · Saved ν at 0.45 mm " +
      d.saved_ratio.toFixed(5);
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }),
    );
    link.download = run + "-material.json";
    link.hidden = $("elasticOutput").hidden = false;
  } catch (error) {
    if (token === version) {
      status.textContent = error.message;
      status.classList.add("issue");
    }
  } finally {
    button.disabled = false;
  }
};
