const $ = (id) => document.getElementById(id);
let generation = 0;

export function setupConvergence(name) {
  const token = ++generation;
  $("convergence").hidden = !name;
  if (!name) return;
  const url = "/convergence/" + name;
  const button = $("sizeButton");
  const status = $("sizeStatus");
  async function load(start) {
    button.disabled = true;
    button.textContent = "Run 12 simulations";
    $("sizeCSV").hidden = $("sizeOutput").hidden = true;
    status.classList.remove("issue");
    status.textContent = start ? "Solving four sheets on three meshes…" : "";
    try {
      const response = await fetch(url, start
        ? { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }
        : { cache: "no-store" });
      if (response.status === 204) return;
      if (!response.headers.get("content-type")?.includes("application/json"))
        throw Error("Study unavailable. Check the dashboard server.");
      const data = await response.json();
      if (token !== generation) return;
      if (!response.ok) throw Error(data.error || "Study unavailable.");
      render(data);
      button.textContent = "Repeat 12 simulations";
      $("sizeCSV").href = url + "?format=csv";
      $("sizeCSV").hidden = $("sizeOutput").hidden = false;
    } catch (error) {
      if (token !== generation) return;
      status.textContent = error.message;
      status.classList.add("issue");
    } finally {
      if (token === generation) button.disabled = false;
    }
  }
  button.onclick = () => load(true);
  load(false);
}

function render(data) {
  const fmt = (v) => v == null ? "—" : v.toFixed(5);
  const rows = $("sizeRows");
  rows.replaceChildren();
  for (const r of data.rows) {
    const last = r.meshes[2];
    const tr = rows.insertRow();
    for (const value of [
      r.size + " × " + r.size,
      ...[0, 1, 2].map((i) => fmt(r.meshes[i]?.ratio)),
      fmt(last?.ratio_change),
      fmt(last?.stiffness),
      last ? (100 * last.stiffness_change).toFixed(2) + "%" : "—",
      fmt(r.size_delta),
      r.stiffness_delta == null ? "—" : (100 * r.stiffness_delta).toFixed(2) + "%",
      r.status === "Pass" || !r.converged ? r.status : "Miss · " + r.status,
    ]) tr.insertCell().textContent = value;
    tr.lastChild.className = r.status === "Pass" ? "ok" : "issue";
  }
  const pass = data.rows.filter((r) => r.status === "Pass").length;
  const unresolved = data.rows.filter((r) => !r.converged).length;
  const rule = data.upper_bound ? "ν ≤ " + data.target : "ν = " + data.target + " ± 0.05";
  $("sizeStatus").textContent =
    rule + " · Minimum stiffness " + data.floor +
    " · " + pass + " of 4 passed · " + (4 - pass - unresolved) +
    " outside limits · " + unresolved + " unresolved";
  $("sizeStatus").classList.toggle("issue", pass !== 4);
  const delta = data.replay_delta;
  $("sizeReplay").textContent = delta
    ? "3 × 3 replay minus saved result at 0.45 mm · Δν " +
      delta.ratio.toExponential(2) + " · Δ stiffness " + delta.stiffness.toExponential(2)
    : "3 × 3 replay unavailable.";
}
