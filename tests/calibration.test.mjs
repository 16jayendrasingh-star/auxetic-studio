import test from "node:test";
import assert from "node:assert/strict";
import {
  calibrate,
  example,
  header,
  modelFor,
} from "../auxetic/static/calibration.mjs";
const m = modelFor(
  {
    rings: [
      [
        [0, 0],
        [20, 10],
      ],
    ],
    depth_mm: 2,
    best: { ratio: -0.5, stiffness: 0.2 },
  },
  "demo",
);
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, a + " != " + b);
const fit =
  "demo,A,fit,0,3,12,10\ndemo,A,fit,.01,8,12.003,10.001\ndemo,A,fit,.02,13,12.006,10.002";
const csv = header + "\n" + fit;
test("independent grip and gauge fits with force offset", () => {
  const d = calibrate(csv, m, 3000);
  close(d.fitted_E_MPa, 2500);
  close(d.specimens[0].nu, -0.4);
  close(d.specimens[0].force_intercept_N, 3);
  assert.equal(d.holdout, null);
  assert.equal(d.uncertainty.fitted_E_MPa.ci95, null);
  assert.equal(d.uncertainty.holdout_observed_minus_fea_nu, null);
  assert.equal(d.fit_sd_MPa, null);
  assert.equal(d.source, "imported-unverified");
});
test("known synthetic error metrics, sample SD and exclusions", () => {
  const d = calibrate(example(m), m, 3250);
  close(d.fitted_E_MPa, 2500);
  close(d.fit_sd_MPa, Math.sqrt(5000));
  close(d.holdout.fitted_slope_mae_N_per_mm, 20);
  close(d.holdout.baseline_slope_mae_N_per_mm, 150);
  close(d.holdout.nu_mae, 0.02);
  assert.equal(d.source, "synthetic");
  assert.ok(d.specimens.every((s) => s.excluded === 1 && s.rows.length === 7));
});
test("changing holdout cannot change E, extra readings do not reweight specimens", () => {
  const other = fit
    .replaceAll(",A,", ",B,")
    .replace(",8,", ",9,")
    .replace(",13,", ",15,");
  const train = csv + "\n" + other + "\n" + other.split("\n").at(-1);
  const a = calibrate(train, m, 3000);
  const b = calibrate(
    train + "\n" + other.replaceAll(",B,fit", ",C,holdout"),
    m,
    3000,
  );
  close(a.fitted_E_MPa, 2750);
  close(b.fitted_E_MPa, a.fitted_E_MPa);
  assert.equal(b.holdout.count, 1);
  assert.deepEqual(a.uncertainty.fitted_E_MPa, b.uncertainty.fitted_E_MPa);
  assert.equal(b.uncertainty.fitted_E_MPa.n, 2);
  assert.equal(
    b.uncertainty.holdout_absolute_error_reduction_N_per_mm.status,
    "single",
  );
});
test("reject leakage, wrong design, malformed data and nonpositive slopes", () => {
  for (const bad of [
    csv.replace("fit", "holdout"),
    csv.replaceAll("fit", "holdout"),
    csv.replace("demo", "other"),
    csv.replace(",13,", ",-42,"),
    csv.replace(",8,", ",NaN,"),
    csv.replace(".02,13", ".009,13"),
    csv.replace("12.006", "12.018"),
    csv.replace("0,3", "1,3"),
    csv.replace("A,fit", "a,fit"),
    header,
  ]) {
    assert.throws(() => calibrate(bad, m, 3250));
  }
  assert.throws(() => calibrate(csv, m, NaN));
});
test("holdout can reveal worse predictions and excluded outliers cannot change fit", () => {
  const hold = fit
    .replaceAll(",A,fit", ",B,holdout")
    .replace(",8,", ",9,")
    .replace(",13,", ",15,");
  const d = calibrate(
    csv + "\ndemo,A,fit,.03,8000,12.007,10.02\n" + hold,
    m,
    3000,
  );
  close(d.fitted_E_MPa, 2500);
  close(d.holdout.baseline_slope_mae_N_per_mm, 0);
  close(d.holdout.fitted_slope_mae_N_per_mm, 100);
  assert.equal(d.specimens[0].excluded, 1);
});
