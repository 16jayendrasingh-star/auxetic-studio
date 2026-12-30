# Auxetic Studio

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-285677)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/License-MIT-00796f)](LICENSE)
[![Tests with pytest and Node](https://img.shields.io/badge/Tests-pytest%20%2B%20Node-285677)](scripts/verify.sh)
[![Verification](https://github.com/16jayendrasingh-star/auxetic-studio/actions/workflows/verify.yml/badge.svg)](.github/workflows/verify.yml)

Design a sheet that expands sideways under tension. Choose a target Poisson’s ratio, search three lattice families, inspect the finite element solution and export a checked STL. The seed 7 example targets −0.50 and predicts **−0.5172** for a 3 × 3 sheet.

**Research status** • Release candidate 0.1.0-rc3. Independent physical validation is pending. In [nine published ABS tests](docs/literature.md), the reconstructed model overpredicted expansion in every specimen.

[Quick start](#quick-start) · [Dashboard](#interactive-dashboard) · [Theory](docs/theory.md) · [Research evidence](#research-evidence) · [Reproduce RC3](docs/release.md) · [Contribute](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

## Quick start

With [uv](https://docs.astral.sh/uv/) and the [Gmsh system libraries](docs/installation.md) installed, run

```bash
git clone https://github.com/16jayendrasingh-star/auxetic-studio.git
cd auxetic-studio
uv sync --locked --python 3.14.9
uv run --locked python -m auxetic.dashboard
```

Open [Auxetic Studio](http://127.0.0.1:5050), keep the defaults and select **Run optimization**. Open **Verification** to inspect both mesh results. Select **FEA** to explore displacement and stress. The [CLI](#command-line) can generate the same design without a browser.

![Seed 7 dashboard showing the rotating solid, sheet outline, displacement and stress during linear tension](docs/demo.gif)

The recording uses simulated linear tension up to 0.1% strain, with displacement magnified 80×. [Static screenshot](docs/dashboard.png) · [Slicer check](docs/slicer.md) · [Example report](docs/example.pdf)

## How a run works

```mermaid
flowchart LR
    UI["Dashboard or CLI"] --> V["Input validation"]
    V --> S["Seeded search"]
    S --> G["Cell geometry"]
    G --> F["Gmsh and plane stress"]
    F -->|Coarse response| S
    S --> R["Refine finalists"]
    R --> A{"Acceptance checks"}
    A -->|Pass| E["Report and verified STL"]
    A -->|Miss| M["Report with failed checks"]
    E --> O["Optional studies"]
```

The dashboard runs Gmsh in a separate process. Optional studies leave the original acceptance decision unchanged. See [theory and model limits](docs/theory.md) and [numerical checks](docs/numerics.md).

## Research evidence

**External benchmark** — In [nine printed ABS tests from one thesis](docs/literature.md), the nonlinear reconstruction overpredicted lateral expansion for every specimen. Errors in the three mean Poisson’s ratios were 25.4%, 27.8% and 56.4%. Physical accuracy for generated designs remains unknown. See the [sample results](docs/literature.csv).

[Sensitivity study](docs/sensitivity.md) — Allowing lateral motion at the grips had the largest effect among the assumptions tested. The actual grip motion is unknown.

[Specimen uncertainty](docs/uncertainty.md) — The Measurements panel reports confidence intervals for fitted modulus and independent holdout comparisons, plus the effect of omitting each fit specimen.

For research use, cite [Auxetic Studio contributors, Auxetic Lattice Generator, 0.1.0-rc3](CITATION.cff) and retain the archive hash and run report. Cite the original experimental sources separately. The [specimen study record](docs/specimen-study.md) describes the open validation work.

## Check a result before using it

Select **Verification** to compare the saved coarse and refined results with their acceptance limits. The panel reports force balance, target or upper-bound compliance, minimum width, normalized stiffness and changes between the two meshes. It also identifies the solver versions. Editing search controls marks the displayed result as belonging to the previous run until the inputs are restored or a new run completes.

The dashboard checks the exact STL bytes before download. It checks the number of connected solids, orientation, enclosed volume, bounds and top-face outline including openings. New exports record SHA-256 digests for the STL and mesh field in report.json. If the field changes, the dashboard blocks field-dependent views, curves, PDFs and ZIPs. Legacy files without a saved digest cannot be checked against their original bytes. An accepted run that fails reinspection has its STL, PDF and ZIP downloads blocked. Each ZIP includes verification.json. These checks can detect inconsistent records and file changes. They do not independently reproduce the simulation or certify physical performance.

[Verification panel](docs/verification.png) · [Example archive](docs/demo-bundle.zip)

## 3D solid extension and linear buckling

Open **Verification → Additional numerical checks** on a saved design. **3D solid tension** calculates the thickness-averaged response of the extruded sheet. **3D linear buckling** compares two symmetry classes under compression. Adjust the first-mode preview amplitude and view tilt. The preview amplitude is illustrative. Download the JSON before changing designs or reloading.

```bash
uv run python -m auxetic.numerics solid runs/demo > solid.json
uv run python -m auxetic.numerics buckling runs/demo > buckling.json
```

Both studies use the saved depth and isotropic base ν = 0.35. Allow several GB of memory for sparse factorization. Buckling results describe an ideal linear model and cannot predict a safe load. See [model, checks and limitations](docs/numerics.md#solid-extension-and-linear-buckling) and [example results](docs/solid-buckling.csv).

## Material-specific linear analysis

Open **Material & files → Material and print direction** on a saved design. Select a published PLA or short-carbon-fiber PLA example, enter custom isotropic E and ν, or supply directional elastic properties. Click **Run material study** to solve the nominal specimen on two meshes. Download the JSON before changing inputs or designs.

```bash
uv run python -m auxetic.constitutive runs/demo --profile PLA+CF --degrees 45
uv run python -m auxetic.constitutive runs/demo --profile isotropic --E1 3250 --nu12 0.35
uv run python -m auxetic.constitutive runs/demo --profile custom --E1 3376 --E2 3125 --G12 1092 --nu12 0.331 --degrees 90
```

The angle runs counterclockwise from horizontal to the material's first axis. Use MPa for all moduli. This optional study leaves optimization, saved fields, PDF, ZIP and nonlinear curves unchanged. The original quick material selector still uses a fixed base ν of 0.35. See [elastic assumptions and profile sources](docs/numerics.md#material-specific-mechanics) and [simulation results](docs/material-response.csv).

## Robust inverse design

Choose **Search mode → Robust target** and a uniform width variation. The optimizer minimizes the worst target error over six cases, combining 3 × 3 and 4 × 4 sheets with nominal, narrower and wider links. It supports all three families. Allow extra time for six simulations per candidate plus refinement.

```bash
uv run python -m auxetic --robust-um 25 --target -0.5 --seed 7 --out runs/robust-example
```

Use a fresh directory. The option accepts 25, 50, 100, 150 or 200 µm. Keep the minimum width plus the variation at or below 1.6 mm. Open **Verification → Robust search scenarios** to inspect individual results. Only all-six passes receive the nominal 3 × 3 STL. The separate width study can probe additional offsets.

The seed 7 example reduced worst absolute error from 0.05747 to 0.03721 on a common fine mesh. See the [case study and limitations](docs/numerics.md#robust-inverse-design) and [paired simulations](docs/robust.csv).

## Additional numerical checks

Open **Verification → Additional numerical checks** on a saved design. Choose a method and click **Run analysis**. You can switch among completed checks for the current design. Download each JSON before changing designs or reloading. These optional results stay in the browser and are excluded from the run ZIP.

| Analysis | What to look for |
|---|---|
| Local mesh refinement | Does the gripped sheet response stabilize as the solver adds triangles in regions of high stress variation? |
| Independent solver comparison | Do linear and quadratic triangles agree, and does each pass its own refinement check? |
| Periodic material properties | How does an ideal repeating lattice respond along different directions, without specimen edges or grips? |

The CLI prints the same analysis results as JSON. Replace `runs/demo` with any saved refined design directory.

```bash
uv run python -m auxetic.numerics adaptive runs/demo
uv run python -m auxetic.numerics benchmark runs/demo
uv run python -m auxetic.numerics periodic runs/demo
```

See [methods, thresholds and example results](docs/numerics.md). Review unresolved checks before relying on a prediction. These analyses do not change the original acceptance decision or establish physical performance.

## Repeat the solve and check sheet size

Open **Verification → Mesh and sheet size sensitivity → Run 12 simulations** on a saved refined design. Alternatively, point the command at a run directory or an individual Pareto design directory.

```bash
uv run python -m auxetic.convergence runs/demo > convergence.csv
```

Each run repeats linear FEA at 0.70, 0.45 and 0.30 mm for 3 × 3 through 6 × 6 sheets. Cell dimensions remain fixed, so the sheet footprint grows. The central 60% gauge and grip rules stay the same. The replay compares the new 3 × 3 result at 0.45 mm against the saved result at that mesh size.

The last two meshes must agree within 0.02 in ν and 5% in normalized stiffness. A pass also requires the finest result to meet the saved ratio, width and stiffness criteria. The CSV records each refinement step. The final row for each size gives its status and signed changes from the 3 × 3 result at 0.30 mm. Stiffness changes are fractions in the CSV. Unresolved sizes have no size comparison. An unresolved reference suppresses all size differences.

The study replaces only `convergence-v2.json` in the run folder. Reloading retrieves the last study if the report digest and numerical package versions still match. The run ZIP includes the study JSON and CSV. The original search decision and STL remain unchanged.

### Results for four saved designs

[Download all 48 simulations with geometry and mesh settings](docs/convergence.csv). These are individual examples. The first three target −0.50 ± 0.05. The Pareto design uses an upper bound.

| Design | 3 × 3 ν | 4 × 4 ν | 5 × 5 ν | 6 × 6 ν |
|---|---:|---:|---:|---:|
| Re-entrant demo | −0.52844 | −0.52430 | −0.53790 | −0.54554 |
| Rotating squares | −0.49985 | −0.27807 | −0.49496 | −0.53516 |
| Anti-tetrachiral hubs | Unresolved | −0.51630 | −0.66785 | −0.74979 |
| Re-entrant Pareto | −1.53919 | −1.47811 | −1.50051 | −1.51157 |

All four 0.45 mm replays reproduced the saved ν and stiffness. The hub design changed by 0.02039 in ν on the next refinement, exceeding the 0.02 threshold. The square design missed its target at 4 × 4 despite passing at the other sizes. Check the intended specimen dimensions before transferring a prediction. Agreement between meshes does not establish a limiting bulk property, bound the true error or validate physical performance.

## Calibrate stiffness and check separate specimens

Open **Measurements → Calibrate stiffness and check separate specimens**. For force and extension data use the [seven-column calibration template](docs/calibration-template.csv) and [specimen worksheet](docs/demo-worksheet.pdf). The existing strain-only workflow below remains available.

Choose separate fit and holdout specimens before inspecting the data. The browser fits an equivalent base modulus from force versus grip extension and compares the original and fitted predictions on holdouts. It reports apparent ν error separately. Download the evidence JSON before switching designs. See the [measurement protocol and model limits](docs/calibration.md). The [demo data](docs/synthetic-calibration.csv) are synthetic. Physical validation remains open.

## Compare measured strains with a saved design

Open **Measurements** on a refined design. Print the specimen worksheet to record gauge locations, dimensions and trial conditions. The shaded region marks the central 60% of each sheet dimension used for the solver fit. The diagram is schematic. Use the same gauge points throughout each trial.

Import a comma-separated file with `trial,length_mm,width_mm`. Enter the horizontal and transverse distances between gauge points in millimeters. For a single trial you can omit the trial column. Use one ID per monotonic loading sequence. The first row per trial is the unloaded reference. Include at least three distinct axial distances within the selected range, counting the reference. Maximum file size is 1 MiB, with up to 20 trials and 5,000 readings.

The browser computes engineering strains from each trial’s initial distances. It fits transverse strain against axial strain by least squares with a free intercept and reports the negative slope as apparent ν. Each trial contributes equally to the mean. The sample standard deviation measures variation between trial slopes. R² describes within-trial linearity. A high R² alone cannot establish agreement with FEA. The default fit limit is 0.1% axial strain. Greater limits may include nonlinear behavior. Gauge distances approximate the solver’s area-weighted fit and may be sensitive to placement and instrument resolution.

Export the comparison before changing designs or refreshing. Imported readings stay in the browser tab and are excluded from server archives. The CSV export preserves excluded rows and identifies the fitted subset. The synthetic example exercises the workflow only. Physical validation is outstanding.

[Worksheet](docs/demo-worksheet.pdf) · [CSV template](docs/gauge-template.csv) · [Synthetic example](docs/synthetic-gauge.csv) · [Dashboard preview](docs/measurements.png)

Run `node --test tests/gauge.test.mjs` for the browser calculation tests in addition to the Python suite.

## Width sensitivity and run archives

Open a refined design and select **Width study** in the section bar. Pick a variation from ±0.025 to ±0.200 mm and run **Check five widths**. Each calculation shifts all nominal link widths by the same amount at offsets −δ, −δ/2, 0, δ/2 and δ. The nominal STL and search settings stay unchanged. A subsequent visit loads the saved results for the chosen variation.

Each sample gets fresh linear FEA on 0.70 and 0.45 mm meshes. A failed convergence check triggers a 0.30 mm mesh. The last two meshes must agree within 0.02 in apparent ν and 5% in stiffness. Unresolved samples are excluded from displayed ranges. The original minimum width and stiffness floor still apply, even when a simulated variation falls outside the nominal search bounds. Target matching requires absolute error ≤ 0.05. Pareto runs require a negative ν at or below the specified limit.

Use **Compare** to compare saved studies at the same variation. Check each design’s acceptance limits before comparing counts. The samples model uniform width error only. They do not cover random local defects, material variation, or print orientation. Passing all five does not guarantee the response between samples.

**Material & files → Download run ZIP** includes the selected material’s linear PDF, solver report, figures, field arrays, current width studies and nonlinear curves. RC3 ignores older cache formats. Recompute each study once to include it in downloads. Accepted designs also include their nominal STL. [Example archive](docs/demo-bundle.zip) · [Width study](docs/width-study.png) · [Side-by-side comparison](docs/width-comparison.png)

## Lattice families and stress maps

Select **Lattice family** before running a target or Pareto search. A run optimizes within one family. The history table identifies each family. The ML mode is available only for re-entrant sheets.

| Family | Geometry | CLI option |
|---|---|---|
| Re-entrant honeycomb | Alternating rows of chevrons and vertical posts | `--family reentrant` |
| Rotating squares | Alternately tilted square plates with 5 mm center-to-corner radius. The link span between facing vertices is 1.2 mm. | `--family squares` |
| Anti-tetrachiral hubs | Circular hubs of radius 2.6 mm at 8 mm spacing. Link offset is 2.6 sin θ mm, alternating by row and column. | `--family antitetrachiral` |

The rotating units use flat grip tabs at the left and right. Their footprints differ. Compare dimensions and loading conditions before interpreting differences in response.

```bash
uv run python -m auxetic --family squares --seed 7 --out runs/squares-example
uv run python -m auxetic --family antitetrachiral --minimum 1.2 --seed 23 --out runs/hubs-example
```

For a refined design, open **FEA → Von Mises stress**. Each triangle shows the quadrature-weighted mean equivalent stress in MPa using the selected modulus. The color scale stays fixed through a cycle. Changing magnification changes the drawing only. Sharp corners and grips can produce mesh-sensitive peaks. The convergence checks cover apparent stiffness and Poisson’s ratio only. A stress map cannot establish a safe load or predict failure.

## Tensile testing and reports

1. In **FEA**, play a tensile cycle or move the strain slider from 0 to 0.1%. The animation scales a linear solution under prescribed displacement. Playback time has no physical meaning.
2. Under **Material response**, choose a flat-printed UltiMaker tensile modulus from the technical data sheets for [PLA](https://um-support-files.ultimaker.com/materials/2.85mm/tds/PLA/Ultimaker-PLA-TDS-v5.00.pdf#page=2) (3250 MPa), [PETG](https://um-support-files.ultimaker.com/materials/2.85mm/tds/PETG/Ultimaker-PETG-TDS-v1.00.pdf#page=2) (1939 MPa) or [TPU 95A](https://um-support-files.ultimaker.com/materials/2.85mm/tds/TPU-95A/TDS-TPU95A-V2.01-250915.pdf#page=2) (67 MPa). Custom accepts an E value in MPa. These are stiffness scenarios. Base ν stays at 0.35. The selection scales force, stress and effective modulus while displacement remains prescribed.
3. Download **Engineering PDF** for a linear report at 0.1% using the selected modulus. New runs with refined solutions also save a default PLA report in engineering.pdf. [Example report](docs/example.pdf).
4. In **Compare saved designs**, select two refined runs. The drawings share a physical scale. Compare footprint, material use, apparent ν and normalized stiffness under the same grip and gauge conventions.
5. Under **Nonlinear tensile test**, choose a final strain from 1% to 10% and solve. Export the converged force, strain, gauge ratio and numerical checks as CSV. The separate nonlinear solve leaves optimization, the linear animation and the PDF unchanged.

The nonlinear model uses a compressible two-dimensional neo-Hookean membrane with quadratic triangles and displacement-controlled Newton steps. Its small-strain tangent matches the linear plane-stress model. Steps require relative free-force residual below 10⁻⁷ and support imbalance below 10⁻⁵. The solver rejects nonpositive deformation determinants at integration points. Unit-modulus curves are cached per design and extension, then scaled by modulus and depth. The presets do not capture material-specific large-strain behavior. Check material calibration, mesh sensitivity and possible self-contact before interpreting results.

[Dashboard example](docs/lab.png)

## Interactive dashboard

From the project root run `uv run python -m auxetic.dashboard` and open [Auxetic Studio](http://127.0.0.1:5050). The server listens only on loopback. Stop it with Ctrl+C.

![Dashboard showing a simulated lattice and the optimization results](docs/dashboard.png)

Set the target, minimum rib width, depth, generation count and seed. Select **Run optimization**. The preview shows the closest feasible candidate on the search mesh as generations finish. The final result can change when the solver refines the mesh. Only designs that pass all checks get an STL link.

Drag to rotate the extrusion or switch to 2D. Select **FEA** to see simulated vertical displacement. Red indicates upward motion and blue indicates downward motion. Each triangle shows the mean of its three vertex values. Set magnification to 0× for the original shape, 1× for true displacement or up to 100× to make movement easier to inspect. The simulation stays at 0.1% axial extension. Older runs without field.npz retain their static plots.

![Interactive displacement view and comparison table](docs/displacement.png)

**Run history** lets you compare results, export a CSV or reopen a design with its inputs. Each search writes to a separate `runs/web-*` directory. Bookmark a result using its URL. Reloading reconnects to an active job while the local server is running. Otherwise the dashboard opens the bookmarked run or the newest saved result. On a fresh checkout, start a search to populate the results. Only one search runs at a time.

## ML-assisted target matching

Choose **ML-assisted target** or run `uv run python -m auxetic --assisted --seed 31 --out runs/fast31`. This mode uses one fixed batch. The generations setting applies to GA and NSGA-II.

The model fits thin-plate radial basis functions to 247 distinct coarse FEA results from the local GA, random and NSGA-II runs in [training.csv](auxetic/training.csv). The snapshot is fixed for repeatability. It covers the same 3 × 3 sheet family and solver assumptions as the dashboard. A seeded Latin hypercube supplies 2,048 candidates. Ranking accounts for predicted target error, low stiffness and distance from training samples. A spacing filter diversifies the eight candidates sent to coarse FEA. Up to three pass to refinement. Only solver values count toward acceptance.

The dashboard shows predicted and measured **simulation** values for the eight candidates. The bar chart reports absolute differences from coarse FEA. The selected design uses the fine mesh. The saved model estimates are specific to this geometry family and mesh. Predictions can be less accurate in sparsely sampled regions.

![Assisted search and solver comparisons](docs/assisted.png)

### Validation and timing

Run `uv run python -m auxetic.surrogate` to evaluate five folds holding out whole tiles in the angle–width plane. The mean absolute errors were 0.00656 for ν and 0.000354 for normalized stiffness. The 90th percentile absolute ν error was 0.00939. These measure agreement with coarse simulations only.

Run `OPENBLAS_NUM_THREADS=1 uv run python compare_search.py` to repeat the [paired benchmark](docs/comparison.csv). The assisted searches averaged 3.23 s and met 3 of 3 targets. The five-generation GA averaged 10.79 s and met 2 of 3. Each used eight or 40 coarse solves respectively, plus three fine solves. The timings include model fitting and exclude generating the historical data, plotting and export. Three trials on one machine provide a limited comparison.

## Compare designs with NSGA-II

Choose **Pareto trade-offs**. The slider becomes an upper limit on ν. A limit of −0.50 accepts −0.60 and excludes −0.45. **Match target** keeps the original ±0.05 tolerance.

NSGA-II minimizes solid area, maximizes normalized axial stiffness and minimizes ν. At fixed depth and material, smaller solid area means less weight. Overall sheet dimensions can vary. Check the exported dimensions before choosing a design for a fixed space.

Eight candidates are evaluated per generation. The solver collects feasible, nondominated candidates across generations and refines up to 16, retaining objective extremes and sampling across the remaining range. It removes unconverged or infeasible results and repeats nondominated sorting on the refined values. This estimates a frontier within the sampled designs. A more extensive search may find better options.

Select **Compare designs** and click a point, use the arrow buttons or select an extreme. The x-axis shows material volume, the y-axis shows normalized stiffness and color represents ν. Each selection loads its own geometry, FEA data, report and checked STL. **Export designs** saves the entire refined frontier as CSV. The run history summarizes the lowest-volume option. A bookmarked design reopens its specific selection. Older reports remain readable.

## Command line

Use Python 3.11+ and uv. Gmsh needs system graphics libraries including libGLU on Linux. Tested on Python 3.14.

```bash
uv sync --locked
uv run python -m pytest -q
uv run python -m auxetic --preview reference.png
uv run python -m auxetic --target -0.5 --minimum 0.8 --depth 3 --out runs/demo
```

Choose a fresh output path per run. The default seed is 7. Change it with `--seed` or adjust `--generations` (default 5). Inspect report.json for the candidate history and refined checks. The command exits with code 1 if no finalist passes. Only passing designs receive a sheet.stl. Import as millimeters. Inspect toolpaths and print a test coupon before relying on physical performance.

## Model and scope

- **Re-entrant geometry** — A 3 × 3 sheet has 5 mm inclined ribs and 8 mm vertical posts. The angle θ is measured inward from horizontal. The horizontal and vertical pitches are 10 cos θ and 16 − 10 sin θ in mm. Width is the nominal buffered rib diameter. Area fraction uses the sheet bounding box.
- **Mechanics** — Gmsh generates triangles. scikit-fem solves quadratic plane stress at 0.1% axial extension. Left and right edges have prescribed horizontal motion with one vertical anchor. An area-weighted affine displacement fit in the central 60% of each dimension gives −εᵧ/εₓ. Axial reaction divided by gross cross section and imposed strain gives apparent stiffness for unit base modulus. The base Poisson’s ratio is 0.35.
- **Search** — Eight candidates per generation vary angle from 3° to 32° and width from the selected minimum to 1.6 mm. Minimum must be at least 0.8 and below 1.6 mm. The stiffness floor of 0.046 rounds the reference coarse result of 0.04628. Top three feasible candidates are rechecked at 0.45 mm after a 0.70 mm search mesh. Limits are 0.02 ratio change, 5% stiffness change and 0.05 final target error.
- **Limits** — Results depend on grips, sheet size and gauge. Optimization remains linear. The nominal search excludes print anisotropy, out-of-plane buckling, damage and contact. Separate material and buckling studies explore some of these effects. Extrusion depth affects volume and force. A failed search does not establish infeasibility.

## Reproduce the comparison

Run `uv run python benchmarks.py` followed by `uv run python -m auxetic.reference`. These refresh the sweep, six trial reports and reference figure under runs/. Each method receives 40 search evaluations plus up to three refinement checks. The three seeds are a small demonstration.

| Seed | GA absolute error | Random absolute error |
|---|---:|---:|
| 7 | 0.01721 | No verified finalist |
| 11 | 0.00088 | 0.05554 |
| 23 | 0.02631 | 0.01050 |

## Slicer review and physical testing

[PrusaSlicer toolpaths](docs/slicer.md) preserved all 13 openings across 15 layers in the demo profile. The [prospective specimen record](docs/specimen-study.md) is ready for a lab study. Independent physical measurements are still pending.

## License

The [MIT license](LICENSE) covers the original project code and documentation. Third-party software, published measurements and other third-party materials retain their own terms. See [benchmark provenance](docs/literature.md) and [material sources](docs/numerics.md#profile-provenance).
