import { setupComparison } from "./compare.js";
const $ = (id) => document.getElementById(id);
const num = (v) => (v == null ? "—" : v.toFixed(4));
export async function historyTable(selected, open) {
  const response = await fetch("/runs", { cache: "no-store" });
  const { records, active, skipped = [] } = await response.json();
  const warning = $("historyWarning");
  warning.hidden = !skipped.length;
  warning.textContent = skipped.length
    ? `Skipped unreadable run reports in ${skipped.join(", ")}. Check report.json in each folder.`
    : "";
  setupComparison(records, selected);
  const body = $("records");
  body.replaceChildren();
  for (const r of records) {
    const row = body.insertRow();
    row.classList.toggle("selected", selected === r.name);
    const title =
      r.name === "demo" ? "Demo" : new Date(r.time * 1000).toLocaleString();
    for (const value of [
      title,
      {
        reentrant: "Re-entrant",
        squares: "Squares",
        antitetrachiral: "Anti-tetrachiral",
      }[r.family],
      r.method,
      r.target.toFixed(2),
      num(r.ratio),
      num(r.error),
      num(r.stiffness),
      r.density == null ? "—" : (100 * r.density).toFixed(1) + "%",
      r.depth + " mm",
      r.seed,
      r.designs ? r.designs + " designs" : r.success ? "Matched" : "No match",
    ]) {
      row.insertCell().textContent = value;
    }
    const button = document.createElement("button");
    button.textContent = selected === r.name ? "Viewing" : "Open";
    button.disabled = selected === r.name;
    button.onclick = () => open(r.name);
    row.insertCell().append(button);
  }
  $("library").hidden = !records.length;
  $("csv").onclick = () => {
    const keys = Object.keys(records[0]);
    const csv = [
      keys.join(","),
      ...records.map((r) =>
        keys
          .map((k) =>
            k === "time" ? new Date(r.time * 1000).toISOString() : r[k],
          )
          .join(","),
      ),
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    link.download = "auxetic-runs.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  const hash = location.hash.slice(1);
  const [base, index] = hash.split("~");
  if (
    !active &&
    /^web-[a-z0-9]+~[0-9]+$/.test(hash) &&
    records.some(
      (r) => r.name === base && Number(index) > 0 && Number(index) < r.designs,
    )
  )
    return hash;
  return (
    active ||
    records.find((r) => r.name === location.hash.slice(1))?.name ||
    records[0]?.name
  );
}
