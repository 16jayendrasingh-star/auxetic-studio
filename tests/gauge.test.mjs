import test from "node:test";
import assert from "node:assert/strict";
import {
  analyzeGauge,
  parseGauge,
  exportGauge,
  header,
  sample,
} from "../auxetic/static/gauge.mjs";

const close = (a, b) =>
  assert.ok(Math.abs(a - b) < 1e-9, `${a} differs from ${b}`);
const trial =
  "length_mm,width_mm\n10,20\n10.005,20.005\n10.010,20.01\n10.02,20.08";
test("strain normalization, slope sign and upper cutoff", () => {
  const result = analyzeGauge(parseGauge(trial), 0.1);
  close(result.ratio, -0.5);
  close(result.trials[0].r2, 1);
  assert.equal(result.sd, null);
  assert.equal(result.trials[0].points.length, 3);
  assert.equal(result.trials[0].all.length, 4);
  assert.notEqual(analyzeGauge(parseGauge(trial), 0.2).ratio, result.ratio);
});

test("separate baselines and equal trial weights", () => {
  const rows = parseGauge(
    header +
      "\nA,10,20\nB,50,50\nA,10.005,20.005\nB,50.01,49.997\nB,50.02,49.994\nB,50.03,49.991\nA,10.01,20.01",
  );
  const result = analyzeGauge(rows, 0.1);
  close(result.trials[0].ratio, -0.5);
  close(result.trials[1].ratio, 0.3);
  close(result.ratio, -0.1);
  close(result.sd, Math.sqrt(0.32));
});
test("zero transverse change has undefined R-squared", () => {
  const result = analyzeGauge(
    parseGauge('﻿"length_mm","width_mm"\r\n1,2\r\n1.0004,2\r\n1.0009,2'),
    0.1,
  );
  close(result.ratio, 0);
  assert.equal(result.trials[0].r2, null);
});
test("reject invalid readings and insufficient distinct distances", () => {
  for (const row of [
    "A,0,3",
    "A,1,NaN",
    "A,1,-2",
    "=x,2,2",
    "A,2,3,4",
    "A,1,1\nA,0.99,1",
  ])
    assert.throws(() => parseGauge(header + "\n" + row));
  assert.throws(() => analyzeGauge(parseGauge(trial), 0.01));
  assert.throws(() => analyzeGauge(parseGauge(trial), 2));
  assert.throws(() =>
    analyzeGauge(parseGauge(header + "\nA,1,1\nA,1,1\nA,1.001,1"), 0.1),
  );
});
test("export labels synthetic readings and keeps excluded rows", () => {
  const csv = exportGauge(
    analyzeGauge(parseGauge(sample), 0.06),
    "demo",
    -0.5,
    true,
  );
  const rows = csv.split("\r\n");
  assert.equal(rows.length, 13);
  assert.ok(rows.slice(1).every((r) => r.startsWith("synthetic,demo,")));
  assert.equal(rows.filter((r) => r.includes(",false,")).length, 4);
});
