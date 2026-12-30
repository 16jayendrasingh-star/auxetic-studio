# Uncertainty across specimens

Open **Measurements → Calibrate stiffness and check separate specimens**. Import a [calibration CSV](calibration.md) or select **Try synthetic calibration**. Download evidence JSON before refreshing or switching designs. The new `uncertainty` object contains the estimates, specimen counts, sample standard deviations, interval status, assumptions and leave-one-out range. Analysis stays in the browser.

## Reading the results

- **Equivalent E** uses one fitted modulus per fit specimen. The leave-one-out range shows how far the mean moves when each fit specimen is omitted in turn. Large changes indicate sensitivity to individual specimens. This range has no confidence level.
- **Holdout ν difference** averages measured ν minus the saved linear prediction. Opposite signs can cancel. Check the existing mean absolute error alongside this signed estimate.
- **Holdout slope error reduction** subtracts absolute fitted error from absolute baseline error for each holdout before averaging. Positive values favor fitting. An interval spanning zero leaves the direction uncertain. Both holdout comparisons treat the fitted model as fixed. Repeating the training process would introduce further variability.

The demo with baseline E of 3250 MPa uses two synthetic fit specimens and two synthetic holdouts. Mean fitted E is 2500 MPa with a 95% interval of 1864.69 to 3135.31 MPa. Omitting one at a time gives 2450 to 2550 MPa. The mean error reduction of 502.614 N/mm has an interval from −479.896 to 1485.123 N/mm. Even this large average improvement leaves room for worse performance. These numbers check calculations only.

## Statistical assumptions

For each quantity, the [two-sided Student t procedure](https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm) uses the specimen mean plus or minus `t(0.975, n−1) × sample SD / √n`. The browser includes SciPy critical values for 1 through 19 degrees of freedom, covering the 20-specimen import limit. Each independent specimen contributes once. Extra readings can change its fitted slope but never its weight.

No holdouts means no holdout interval. One specimen or no numerically resolved scatter gives no interval. Negative limits remain visible even for E because truncation would hide poor precision. The intervals assume independent, approximately normal specimen quantities. Paired changes in absolute error may be skewed. Small samples make these assumptions hard to check. Intervals are individual, with no multiple-comparison adjustment. They describe uncertainty in means and cannot establish a range for future specimens, account for systematic bias or separate instrument effects from specimen variation.

## External comparison

The [published benchmark data](literature.md) contain three measurements per printed design. The script uses only the 0.52 mm predictions and pairs each with its own recalculated measurement. It preserves the benchmark’s **prediction minus observation** sign, the reverse of the dashboard's local ν comparison. Rounding in the published group means accounts for slight differences from the original benchmark.

| Model | Specimens | Mean signed ν error | 95% interval for mean |
|---|---:|---:|---:|
| 1 | 3 | −0.857 | −0.991 to −0.723 |
| 2 | 3 | −1.302 | −2.080 to −0.524 |
| 3 | 3 | −0.598 | −0.699 to −0.497 |

All three intervals lie below zero under the stated assumptions. The original model overpredicted lateral expansion in this study. Three specimens per design provide limited evidence. Reusing these observations for different meshes or grip assumptions adds no independent samples. The results do not validate a generated design.

Reproduce the [external summary](benchmark-uncertainty.csv) with `node scripts/benchmark-uncertainty.mjs`. Run `node --test tests/*.test.mjs` and `.venv/bin/python -m pytest -q` for regression checks.

## Physical evidence still needed

Use the [specimen protocol](calibration.md) to record the saved design, print conditions, as-built dimensions, grip movement and instrument resolution. Select the baseline, tolerable errors and specimen roles before seeing outcomes. Keep independent holdouts separate from tuning. Preserve raw readings and the JSON export. No actual measurements from locally generated sheets were available for this study.
