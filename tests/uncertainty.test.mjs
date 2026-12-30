import test from "node:test";
import assert from "node:assert/strict";
import { meanInterval, uncertainty } from "../auxetic/static/uncertainty.mjs";
const near = (a, b) =>
  assert.ok(Math.abs(a - b) < 1e-7, a + " differs from " + b);
test("Student t for 2, 3 and 20 independent specimens", () => {
  const pair = meanInterval([2450, 2550]);
  near(pair.ci95[0], 2500 - 50 * 12.7062047364);
  near(pair.ci95[1], 2500 + 50 * 12.7062047364);
  near(meanInterval([1, 2, 3]).ci95[0], 2 - 4.30265272975 / Math.sqrt(3));
  near(
    meanInterval(Array.from({ length: 20 }, (_, i) => i)).ci95[1],
    9.5 + 2.0930240544 * Math.sqrt(35 / 20),
  );
});
test("missing, identical and invalid specimens", () => {
  assert.equal(meanInterval([]), null);
  assert.equal(meanInterval([1]).status, "single");
  assert.equal(meanInterval([1, 1, 1 + Number.EPSILON]).ci95, null);
  assert.throws(() => meanInterval([NaN]));
  assert.throws(() => meanInterval(Array(21).fill(1)));
});
test("paired reductions preserve regressions and take absolute errors before differencing", () => {
  const fit = [1, 2, 6].map((equivalent_E_MPa) => ({ equivalent_E_MPa }));
  const hold = [
    [1, -4],
    [-3, 2],
  ].map(([original_error_N_per_mm, fitted_error_N_per_mm]) => ({
    original_error_N_per_mm,
    fitted_error_N_per_mm,
    nu_difference: 0.1,
  }));
  const u = uncertainty(fit, hold);
  assert.deepEqual(u.leave_one_fit_out_E_MPa, [1.5, 4]);
  const gain = u.holdout_absolute_error_reduction_N_per_mm;
  assert.equal(gain.mean, -1);
  near(gain.sd, Math.sqrt(8));
  assert.equal(u.holdout_observed_minus_fea_nu.status, "no-resolved-scatter");
});
