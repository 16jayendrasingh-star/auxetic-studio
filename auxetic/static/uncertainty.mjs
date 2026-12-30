// scipy.stats.t.ppf(.975, df), df = 1..19. CSV imports allow at most 20 specimens.
const critical = [
  12.706204736174694, 4.302652729749462, 3.1824463052837078, 2.7764451051977934,
  2.5705818356363146, 2.4469118511449786, 2.364624251592784, 2.306004135204166,
  2.262157162798205, 2.228138851986274, 2.200985160091639, 2.1788128296672284,
  2.1603686564627913, 2.144786687917804, 2.131449545559776, 2.1199052992212546,
  2.1098155778333156, 2.1009220402410382, 2.0930240544083087,
];
const mean = (xs) => xs.reduce((a, b) => a + b, 0) / xs.length;

export function meanInterval(values) {
  const n = values.length;
  if (n > critical.length + 1 || !values.every(Number.isFinite))
    throw Error("Invalid specimen values.");
  if (!n) return null;
  const estimate = mean(values);
  const sd =
    n > 1
      ? Math.sqrt(values.reduce((s, x) => s + (x - estimate) ** 2, 0) / (n - 1))
      : null;
  if (!Number.isFinite(estimate) || (sd !== null && !Number.isFinite(sd)))
    throw Error("Specimen range exceeded.");
  const scale = Math.max(...values.map(Math.abs));
  const status =
    n === 1
      ? "single"
      : sd <= 32 * Number.EPSILON * scale
        ? "no-resolved-scatter"
        : "estimated";
  const half =
    status === "estimated" ? (critical[n - 2] * sd) / Math.sqrt(n) : null;
  return {
    n,
    mean: estimate,
    sd,
    status,
    ci95: half === null ? null : [estimate - half, estimate + half],
  };
}

export function uncertainty(fit, hold) {
  const moduli = fit.map((s) => s.equivalent_E_MPa);
  const omitted =
    moduli.length > 1
      ? moduli.map((_, i) => mean(moduli.filter((_, j) => i !== j)))
      : [];
  return {
    method:
      "Two-sided Student t intervals for independent, approximately normal specimen values. Holdout results condition on the fitted model.",
    limitations:
      "Small samples are fragile. Excludes systematic error and separate instrument uncertainty. No prediction interval or validation verdict.",
    fitted_E_MPa: meanInterval(moduli),
    leave_one_fit_out_E_MPa: omitted.length
      ? [Math.min(...omitted), Math.max(...omitted)]
      : null,
    holdout_observed_minus_fea_nu: meanInterval(
      hold.map((s) => s.nu_difference),
    ),
    holdout_absolute_error_reduction_N_per_mm: meanInterval(
      hold.map(
        (s) =>
          Math.abs(s.original_error_N_per_mm) -
          Math.abs(s.fitted_error_N_per_mm),
      ),
    ),
  };
}
