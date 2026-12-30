const $ = (id) => document.getElementById(id);
const titles = {
  reentrant: "Re-entrant",
  squares: "Rotating squares",
  antitetrachiral: "Anti-tetrachiral",
};
let sequence = 0;
let widthSequence = 0;
async function compareWidths() {
  const token = ++widthSequence;
  const tolerance = $("compareWidth").value;
  for (const id of ["leftRun", "rightRun"]) {
    const label = $(id + "Width");
    label.textContent = "Loading…";
    try {
      const response = await fetch("/width/" + $(id).value + "/" + tolerance, {
        cache: "no-store",
      });
      if (token !== widthSequence) return;
      if (response.status === 204) {
        label.textContent = "No saved study at this variation";
        continue;
      }
      if (!response.ok) throw Error();
      const result = await response.json();
      if (token !== widthSequence) return;
      const ratios = result.rows
        .filter((row) => row.converged)
        .map((row) => row.ratio);
      const span = ratios.length
        ? " · ν range " +
          Math.min(...ratios).toFixed(3) +
          " to " +
          Math.max(...ratios).toFixed(3)
        : "";
      const rule = result.upper_bound
        ? "ν ≤ " + result.target
        : "ν = " + result.target + " ± 0.05";
      label.textContent =
        rule +
        " · " +
        result.passed +
        "/5 passed · " +
        result.unresolved +
        " unresolved" +
        span;
    } catch {
      if (token === widthSequence) label.textContent = "Study unavailable";
    }
  }
}
$("compareWidth").append(
  ...Array.from($("microns").options, (o) => o.cloneNode(true)),
);
$("compareWidth").onchange = compareWidths;
document.addEventListener("study-saved", () => {
  $("compareWidth").value = $("microns").value;
  compareWidths();
});
export function setupComparison(records, selected) {
  const valid = records.filter((r) => r.ratio != null);
  $("compare").hidden = valid.length < 2;
  if (valid.length < 2) return;
  const first = valid.find((r) => r.name === selected) || valid[0];
  const second =
    valid.find((r) => r.family !== first.family) ||
    valid.find((r) => r !== first);
  for (const [id, pick] of [
    ["leftRun", first],
    ["rightRun", second],
  ]) {
    const select = $(id);
    select.replaceChildren();
    for (const r of valid)
      select.add(
        new Option(
          titles[r.family] +
            " · ν " +
            r.ratio.toFixed(4) +
            " · " +
            r.method +
            " · " +
            r.name.slice(-5),
          r.name,
        ),
      );
    select.value = pick.name;
    select.onchange = compare;
  }
  compare();
}
async function compare() {
  const token = ++sequence;
  compareWidths();
  const panel = $("sideBySide");
  try {
    const reports = await Promise.all(
      ["leftRun", "rightRun"].map((id) =>
        fetch("/result/" + $(id).value).then((r) => r.json()),
      ),
    );
    if (token !== sequence) return;
    const bounds = reports.map((r) =>
      [0, 1].map((axis) => {
        const coords = r.rings[0].map((p) => p[axis]);
        return [Math.min(...coords), Math.max(...coords)];
      }),
    );
    const size = 1.1 * Math.max(...bounds.flat().map(([a, b]) => b - a));
    panel.replaceChildren();
    reports.forEach((r, i) => {
      const b = r.best;
      const div = document.createElement("div");
      const [x, y] = bounds[i].map(([a, b]) => (a + b) / 2);
      const path = r.rings
        .map(
          (ring) =>
            "M" +
            ring.map(([a, b]) => [a - x, y - b].join(",")).join(" ") +
            "Z",
        )
        .join("");
      const width = bounds[i][0][1] - bounds[i][0][0],
        height = bounds[i][1][1] - bounds[i][1][0];
      const metrics = [
        ["Apparent ν", b.ratio.toFixed(4)],
        ["Normalized stiffness", b.stiffness.toFixed(4)],
        ["Area fraction", (100 * b.density).toFixed(1) + "%"],
        [
          "Dimensions (mm)",
          [width, height, r.depth_mm].map((n) => n.toFixed(1)).join(" × "),
        ],
        [
          "Volume",
          (width * height * b.density * r.depth_mm).toFixed(1) + " mm³",
        ],
      ];
      div.innerHTML =
        `<svg viewBox="${-size / 2} ${-size / 2} ${size} ${size}" aria-label="${titles[r.family || "reentrant"]}"><path fill-rule="evenodd" fill="${i ? "#395c93" : "#00796f"}" d="${path}"/></svg>` +
        metrics
          .map(([k, v]) => `<div class="row">${k}<b>${v}</b></div>`)
          .join("");
      panel.append(div);
    });
  } catch {
    panel.textContent = "Could not read both saved designs.";
  }
}
