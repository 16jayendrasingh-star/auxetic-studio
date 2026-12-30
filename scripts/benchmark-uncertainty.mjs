// Only for this repository's numeric, unquoted literature CSV.
import { readFileSync } from "node:fs";
import { meanInterval } from "../auxetic/static/uncertainty.mjs";
const [header, ...lines] = readFileSync(
  new URL("../docs/literature.csv", import.meta.url),
  "utf8",
)
  .trim()
  .split(/\r?\n/);
const columns = header.split(",");
const rows = lines
  .map((line) =>
    Object.fromEntries(
      line.split(",").map((value, i) => [columns[i], Number(value)]),
    ),
  )
  .filter((r) => r.mesh_mm === 0.52);
if (rows.length !== 9) throw Error("Expected nine fine-mesh predictions");
console.log("model,n,mean_predicted_minus_recomputed_nu,sd,lower95,upper95");
for (const model of [1, 2, 3]) {
  const samples = rows.filter((r) => r.model === model);
  if (
    samples
      .map((r) => r.sample)
      .sort()
      .join() !== "1,2,3"
  )
    throw Error("Missing or duplicate specimen");
  const stats = meanInterval(
    samples.map((r) => r.predicted_nu - r.recomputed_nu),
  );
  console.log(
    [model, stats.n, stats.mean, stats.sd, ...(stats.ci95 ?? ["", ""])].join(
      ",",
    ),
  );
}
