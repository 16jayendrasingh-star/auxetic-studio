# Demo specimen study record

**Status • prospective, no readings collected.** Save a dated copy before looking at any results. Complete the blanks with the testing lab. This is a proposed comparison for the seed 7 demo. A slicer review cannot establish the printed response.

## Identify the test

| Field | Record |
|---|---|
| Run / nominal solid | demo • 31.1391 × 38.4098 × 3 mm |
| STL SHA-256 | `d7c19dd677546b5df32ac270943684d8046b735a599ec43ed39f43ab84547182` |
| Nominal linear predictions | ν = −0.51720717, normalized stiffness = 0.20896017 |
| Proposed baseline | PLA, 3250 MPa. Record any change and source before testing. |
| Date, lab and raw file IDs | |
| Material, lot, build orientation, printer and profile | |
| Print batch and as-built dimensions per specimen | |
| Grip faces, local gauge positions, strain rate and conditions | |
| Force, grip and gauge instruments, calibration and resolution | |
| Primary comparison and predeclared acceptable errors | |

## Reserve independent specimens

An example small pilot uses six separate sheets. Label D01, D02 and D03 for fitting and D04, D05 and D06 for holdout. Allocate physical sheets to IDs before inspecting measurements. Record any exclusions and reasons. Three per group gives imprecise intervals. No sample size or acceptance threshold has been established for qualification.

Follow the lab’s approved tensile procedure and the [measurement protocol](calibration.md). Use one [worksheet](demo-worksheet.pdf) per sheet. Fill the [CSV](calibration-template.csv) with synchronized actual readings, using run `demo` and roles `fit` or `holdout`. Start each specimen with the unloaded reading. Include at least three distinct grip and local axial distances in the shared 0–0.1% strain range. Preserve the original readings including exclusions. Grip displacement at 0.1% is about 0.03114 mm. Confirm that measurement resolution can distinguish these changes.

## Analyse once the data exist

Import the CSV in Measurements on the saved demo. Estimate equivalent modulus from fit sheets only. For each holdout report observed ν minus predicted ν and the reduction in absolute force slope error (baseline absolute error minus fitted absolute error). A positive reduction means the prediction improved. Retain specimen values, intervals, omissions and any disagreement. Archive the downloaded evidence JSON with raw data privately. See [uncertainty](uncertainty.md) for limitations.

| Outcome | Result |
|---|---|
| Fit and reserved counts, exclusions | Pending |
| Equivalent modulus and 95% interval | Pending |
| Mean holdout ν error and 95% interval | Pending |
| Paired reduction in absolute force slope error and 95% interval | Pending |
| Deviations, interpretation and scope | Pending |
