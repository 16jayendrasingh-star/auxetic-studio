# Which assumptions change the prediction?

Allowing the ends to slide sideways gave the largest change in apparent Poisson’s ratio for each [Ling benchmark design](literature.md). It brought Models 1 and 2 much closer to the experimental means, crossing from too much predicted expansion to too little. Model 3 still showed 44.9% error. We kept the original clamped benchmark and all dashboard defaults unchanged.

## Results

Each cell shows the mean predicted ν on the 0.52 mm mesh followed by its absolute percentage error relative to the published mean. Three specimens contribute to each mean.

| Assumption | Model 1 | Model 2 | Model 3 |
|---|---:|---:|---:|
| Published experimental mean | −3.374 | −4.680 | −1.060 |
| Original clamped ends | −4.230 (25.4%) | −5.982 (27.8%) | −1.658 (56.4%) |
| Thinner inclined ribs | −4.362 (29.3%) | −6.215 (32.8%) | −1.717 (62.0%) |
| Thicker inclined ribs | −4.097 (21.4%) | −5.760 (23.1%) | −1.612 (52.1%) |
| Laterally sliding ends | −3.110 (7.8%) | −4.613 (1.4%) | −1.536 (44.9%) |
| Added axial stiffness | −4.306 (27.6%) | −6.120 (30.8%) | −1.710 (61.3%) |
| Added transverse stiffness | −4.234 (25.5%) | −5.990 (28.0%) | −1.631 (53.8%) |

[All 108 predictions](sensitivity.csv) cover nine specimens, six assumptions and two meshes. They reuse the same nine published observations. The 18 baseline predictions reproduce the original benchmark within 1e−8. Across all scenarios, the largest sample change from 0.80 to 0.52 mm was 0.01522 or less in absolute ν. Changes smaller than this scale deserve caution, particularly the transverse stiffness effects in Models 1 and 2.

## What changed

Each scenario changes one assumption. The observed axial strain sets the displacement in every run. The original four edge pairs and nonlinear load steps remain in use.

- Inclined ribs vary from the nominal 0.78 mm to 0.68 or 0.88 mm. Post width stays 1.56 mm. Each post length changes by half the projected change in rib thickness so that the inclined centre lines, repeat pitch and outer dimensions stay fixed. Gauge tips move with the joints. These uniform offsets are sensitivity probes. Local gaps and rough surfaces are omitted.
- Sliding ends retain the prescribed axial displacement. All lateral end displacements are free except a single anchor that removes rigid translation. This idealization omits actual plates, friction and grip flexibility.
- Directional stiffness adds energy per unit base modulus of `k (|F a|² − 1)² / 8`. Here F is the deformation gradient, a is the axial or transverse reference unit vector and k is 0.5. The added term acts in both tension and compression. The value is an illustrative choice with no calibration to printed ABS.

## Interpretation and next measurement

The comparison uses the same study that revealed the discrepancy. Choosing the closest scenario after seeing these data would give an optimistic estimate of future accuracy. The experiment does not establish that the actual grips slid. A useful next measurement is lateral motion at the gripped posts alongside the interior gauges. Measure inclined rib widths on the same specimens and reserve separate specimens for checking any resulting model change.

## Reproduction

Run from the project root. Reduce the worker count for machines with limited memory. Each worker uses an isolated process for Gmsh.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m auxetic.sensitivity --workers 2 > /tmp/predictions.csv 2> /tmp/summary.csv
.venv/bin/python -m pytest -q tests/test_sensitivity.py
```

The [study module](../auxetic/sensitivity.py) writes individual results to standard output and the 18 grouped comparisons to standard error. The summary reports the largest paired change between meshes and uses the benchmark threshold of 0.02. This screens numerical sensitivity only.
