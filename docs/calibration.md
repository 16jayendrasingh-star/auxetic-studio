# Tensile calibration and independent comparison

**Physical evidence pending.** The included readings are synthetic. The workflow evaluates one saved, nominal finite sheet at a time. It uses the original linear, isotropic, plane-stress model with base ν = 0.35. It does not calibrate the 3D, nonlinear, orthotropic, periodic or buckling models. For robust runs it covers the nominal design only.

## Before comparing predictions

1. Identify the printed design using its saved run ID and STL checksum when available. Check as-built dimensions against the sheet and record differences. Use the corresponding individual Pareto design ID where applicable.
2. Define one material, print orientation, process and specimen geometry per study. Record batch, measurement equipment, instrument resolution, grip and gauge locations and loading conditions. A small displacement relative to instrument resolution can make a fitted slope unreliable.
3. Assign physical specimens to **fit** or **holdout** before inspecting the results. Use independent specimens, one sequence per ID. Repeated readings or repeated loading of one specimen do not count as new independent specimens. Save the intended baseline E and comparison criteria in advance. Changing them after viewing holdouts makes the comparison exploratory.
4. Use matching horizontal tension data. Record actual change in separation of the modeled grip faces, force, and the two local gauge distances. Machine travel can include fixture compliance or slip. The central gauge is a separate local measurement. The demo's 0.1% extension corresponds to only about 0.03114 mm across its grips. A 10 mm local gauge changes by just 0.010 mm at 0.1% strain.
5. Keep the original data, [worksheet](demo-worksheet.pdf), run report, study export and notes together. Use the lab's approved test procedure. This is a data recording and analysis protocol.

## File format

Use the [blank CSV template](calibration-template.csv). The [synthetic file](synthetic-calibration.csv) is for the saved demo only. The dashboard can also generate synthetic readings for the selected design.

| Column | Meaning |
|---|---|
| run | Exact saved ID shown in Measurements, such as demo |
| specimen | Unique ID, up to 40 letters, digits, periods, underscores or hyphens, starting with a letter or digit |
| role | fit or holdout, fixed for the entire specimen |
| extension_mm | Change in grip separation since the unloaded reference, starting at zero |
| force_N | Synchronized axial tensile force in newtons |
| length_mm | Actual axial distance between local gauge points |
| width_mm | Actual transverse distance between local gauge points |

Use unquoted fields, decimal points and one row per reading. The file limit is 1 MiB, 20 specimens and 5,000 readings. Both extension and axial gauge length must be nondecreasing per specimen. Include at least three distinct grip extensions and three distinct local axial distances in the common fit range. The first row per specimen is the unloaded reference. The browser rejects an ID shared between roles. It cannot detect one physical specimen relabeled with different IDs.

## Calculation

The common range requires both grip strain and local axial strain to be at most 0.1%. Excluded rows remain in JSON with `used` set to false. Fit force against grip extension by ordinary least squares with a free intercept for each specimen. Reject nonpositive or undefined slopes. Independently fit apparent ν as the negative slope of transverse strain against axial gauge strain using the same rows. Gauge strain uses each specimen's unloaded local distances.

With nominal length L, gross height H, depth d and saved normalized stiffness k, the predicted force slope is E k H d / L. Divide each observed force slope by k H d / L to obtain an equivalent modulus in MPa. The fitted E is the arithmetic mean across fit specimens. Its sample SD describes between-specimen scatter and requires two fit specimens. The equivalent modulus absorbs effects of geometry, fixtures and model error. It cannot uniquely identify a material constant.

For each holdout, compare both predicted force slopes against the observed slope. The table uses prediction minus observation for force slopes and observed minus FEA for ν. Mean absolute errors give every holdout the same weight. A higher error after fitting is reported as observed. Without holdouts the workflow reports a fit only. E scaling leaves linear ν unchanged, so ν error provides a separate check. High R² describes linearity within a specimen and cannot establish prediction accuracy. Instrument uncertainty and systematic bias are not included in the SD.

## Reproduction and privacy

Open **Measurements → Calibrate stiffness and check separate specimens**. Choose the baseline E in MPa, import the file and download evidence JSON before switching designs or reloading. The export includes model inputs, raw readings, row inclusion, fit statistics, holdout errors, source label and optional notes. Store it accordingly. No readings or notes enter the server, PDF or run archive. Imported files are unverified. Synthetic examples use dedicated IDs and a synthetic source label.

With the demo and baseline 3250 MPa, **Try synthetic calibration** uses two fit specimens with equivalent moduli 2450 and 2550 MPa, and two holdouts at 2400 and 2600 MPa. Expected fitted E is 2500 MPa. Four rows exceed the range. Expected holdout slope MAEs are 579.939 N/mm before and 77.325 N/mm after fitting. These numbers are a calculation check only. Run `node tests/calibration.test.mjs` and `node tests/gauge.test.mjs` for independent fixtures, including a case where fitting worsens the holdout error.

See [uncertainty across specimens](uncertainty.md) for confidence intervals, paired holdout comparisons and the effect of omitting individual fit specimens.
