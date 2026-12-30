# How well did the solver predict printed ABS lattices?

The solver ranked the three designs in the same order as the tests. **It overpredicted lateral expansion in all nine specimens.** Even the closest model mean missed by 25%. Use these results to judge the limits of this reconstruction. They cannot establish the accuracy of a saved design or supply a correction factor for it.

The measurements come from [Yiru Ling’s 2017 Australian National University MPhil thesis, Chapter 6 and Appendix C](https://openresearch-repository.anu.edu.au/bitstreams/447b5f08-322d-4b33-aa69-5b79a698cd69/download#page=66). This is one study with three printed specimens per design. The software uses the reported axial strains and makes no fit to the measured transverse response.

| Model | Measured mean ν | Thesis ANSYS ν | Our mean ν | Our signed error | Absolute error relative to measured mean | Largest final mesh change in ν |
|---|---:|---:|---:|---:|---:|---:|
| 1 | −3.374 | −4.279 | −4.230 | −0.856 | 25.4% | 0.00922 |
| 2 | −4.680 | −6.045 | −5.982 | −1.302 | 27.8% | 0.01521 |
| 3 | −1.060 | −1.690 | −1.658 | −0.598 | 56.4% | 0.00760 |

Model 2 has the largest absolute discrepancy. Model 3 has the largest percentage error because the measured ratio is smaller in magnitude. Both simulations predict stronger auxetic behavior than observed. The thesis simulation used one prescribed displacement, equivalent to about 3 mm after scaling. The two simulations therefore have slightly different loading conditions.

## Reproduce the comparison

From the project root with dependencies installed, run

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python -m auxetic.literature > /tmp/ling-recheck.csv
.venv/bin/python -m pytest -q tests/test_literature.py
```

The command prints one JSON summary per model to standard error. Compare the CSV with the [27 reference rows](literature.csv) by model, sample and nominal mesh size. Each specimen appears at three mesh sizes. The tests rerun one coarse model and check the stored data for all three. See [inputs and geometry](../auxetic/literature.py) and [nonlinear solver](../auxetic/nonlinear.py).

## Reconstruction choices

- Table 6-1 and Appendix B give the rib geometry. Before the 0.52 print scale, the inclined rib thickness is 1.5 mm, post width 3 mm and clear transverse span 15 mm. Post lengths are 33, 42 and 33 mm with angles of 30°, 30° and 60° respectively. Six alternating rows of nine posts give 48 inclined ribs and 17 enclosed openings. The reconstruction uses the photographed array in Figure 6-1 and measured spans for strain normalization. Other array sizes appear in the thesis.
- The local x axis follows vertical tension. The nominal scaled width is 76.44 mm and heights are 115.500, 171.660 and 173.496 mm. Appendix C reports widths of 76, 76.5 and 76 mm and heights of 114.5, 169.5 and 171.5 mm. We apply each reported extension divided by **measured** height to the nominal model. The three strains run in increasing order after two smaller loading steps. Output preserves specimen order.
- At each end, post tips have prescribed axial motion and zero transverse motion. This idealizes rigid attachment. The end beams, plates and grip compliance are omitted. Following Figure 6-4, four pairs of exterior corners on the internal rows approximate the optical markers. The gauge averages opposite-edge displacement differences and divides by nominal width. Apparent ν equals minus transverse strain divided by axial strain.
- The quadratic triangle solver uses the project's 2D compressible neo-Hookean law with base ν = 0.35 and unit modulus. Under prescribed motion a common modulus factor cancels from equilibrium. This comparison addresses displacement ratios only. It does not assess force, material strength, out-of-plane motion, print anisotropy or damage. Section 6.5.2 discusses manufacturing differences including gaps in Model 2. These data cannot isolate the cause of the discrepancies.

## Data audit

For each specimen, recompute ν from the stage 62 expansion divided by measured width, then negate and divide by measured axial strain. The rounded inputs reproduce the individual Table 6-2 ratios within 0.0011. Table 11-3 repeats a Model 2 label internally. Its caption, order and dimensions indicate Model 3. Its first ratio is −1.014 versus −1.013 in Table 6-2. The CSV retains the recalculated ratios and the reported group means separately.

Sample error uses the recalculated value. Group error uses the mean of three predictions at 0.52 mm minus the Table 6-2 mean. The ANSYS column comes from Table 6-3 and plays no role in either calculation.

The nominal mesh sizes are 1.20, 0.80 and 0.52 mm. The numerical screen checks whether every sample changed by at most 0.02 in absolute ν on the final refinement. All three groups meet this screen. It gives no bound on physical error. Residual and reaction imbalance are recorded separately. Further work should measure actual rib dimensions, grip motion and marker positions on independent specimens before attempting calibration.
