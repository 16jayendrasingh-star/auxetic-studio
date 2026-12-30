# Auxetic Lattice Generator 0.1.0-rc3

Source release candidate • 30 December 2026 • Linux x86-64

This snapshot supports computational research on inverse design of finite auxetic sheets. The reproducibility target is a seeded search, a refined elastic response and an exported solid. The candidate label identifies this archive of the 0.1.0 project. The [MIT license](../LICENSE) applies to original code and documentation. Third-party materials are excluded.

## Verify a fresh copy

To verify a checkout, start with the [installation guide](installation.md) and run `bash scripts/verify.sh`. To verify the reproducible source ZIP, [build it from the checkout](#build-the-source-archive) and place it with its adjacent checksum in a new directory. The reference host ran Ubuntu 24.04, CPython 3.14.9, uv 0.14.0 and Node 22.24.0. Install Bash, GNU coreutils, unzip, Node and uv. Gmsh needs system graphics libraries including libGLU. Python packages and their hashes are in [uv.lock](../uv.lock). The lock does not pin system libraries, Python itself, Node or the browser. Other Python versions allowed by the project have not been checked for this release.

```bash
set -e
name=auxetic-lattice-generator-0.1.0-rc3
sha256sum -c "$name.zip.sha256"
unzip -q "$name.zip"
cd "$name"
sha256sum -c --quiet SHA256SUMS
uv sync --locked --python 3.14.9
bash scripts/verify.sh
```

The first sync needs network access or a populated uv cache. The script checks the installed environment offline, runs the browser math tests under Node, regenerates the uncertainty CSV and compares every byte, runs pytest, then starts a fresh CLI solve in temporary storage. No saved run or running web server is required. A nonzero exit means verification is incomplete. Keep the original files and the failing command output for diagnosis.

## Reference calculation

To keep a copy for inspection, run these commands from the extracted project with no existing `runs/demo`. The last command starts the local dashboard at [127.0.0.1](http://127.0.0.1:5050/).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -m auxetic --seed 7 --generations 5 --target -0.5 --minimum 0.8 --depth 3 --out runs/demo
sha256sum runs/demo/sheet.stl
.venv/bin/python -m auxetic.dashboard
```

Compare `report.json` with the [archived demo](demo-bundle.zip). The 3 × 3 re-entrant sheet uses 40 coarse GA evaluations and three refined candidates. The winning cell has angle 8.885945° and width 1.499132 mm. The 0.45 mm mesh gives apparent ν = −0.5172071743 and normalized stiffness 0.2089601746. The automated replay uses absolute tolerance 1e−8 on both values, rechecks the recorded acceptance criteria and geometry, and requires this exact STL SHA-256.

```text
d7c19dd677546b5df32ac270943684d8046b735a599ec43ed39f43ab84547182
```

The solid measures approximately 31.1391 × 38.4098 × 3 mm with volume 1362.07 mm³. The replay compares direct and bundled STL downloads and checks rejection of a damaged file. PDF metadata, rendered figures and timing may vary. If STL bytes differ, compare the solver versions, selected cell, mesh responses and geometry before drawing conclusions. Keep the discrepancy in the record.

For a browser check, reopen the saved demo, confirm 40 evaluations and a successful verification, reload at desktop and 390 px widths, and check for missing assets or horizontal overflow. The Flask tests exercise data and export routes. The visual check is manual.

## Release notes and evidence

RC3 checks study provenance, validates inputs before searches and stages CLI and dashboard exports. RC2 added the slicer review, prospective specimen study record and license. The snapshot includes the three lattice families, GA, surrogate screening, Pareto exploration, robust target matching, independent numerical studies, browser-local measurements and the external comparison. The release includes the source inventory, integrity checks and clean replay. Binary STL verification now rejects inconsistent triangle counts and file lengths before parsing. Search settings and solver acceptance limits are unchanged.

| Research question | Evidence and interpretation |
|---|---|
| What does the optimization target measure? | [Model and scope](../README.md#model-and-scope) defines the loading, central gauge and stiffness floor. The [paired search trials](comparison.csv) cover three targets. Timing depends on hardware. |
| How stable are the predictions? | [Numerical studies](numerics.md) explain the mesh, size, width, material, periodic and solid checks. [Finite sheets](convergence.csv) include one unresolved final comparison and three ratio misses. The [robust study](robust.csv) compares six discrete scenarios per design. |
| Do measured specimens agree? | [Ling reconstruction](literature.md) compares nine published ABS tests. All nine predicted too much expansion. Mean errors by design were 25.4%, 27.8% and 56.4%. [Sensitivity](sensitivity.md) varies one assumption at a time. [Uncertainty](uncertainty.md) uses three specimens per design. |
| How should new measurements be handled? | The [demo study record](specimen-study.md) reserves independent sheets. The [calibration protocol](calibration.md) separates fitted and reserved specimens. Synthetic CSVs demonstrate the calculation only. Preserve raw readings, units, run identifier, material, print settings and specimen assignments. |

The suite checks archived results and selected live cases. Full mesh studies, search timings and the 108 sensitivity predictions are optional reruns described in the linked studies. Record the archive checksum, host and package versions, command, seed, cell family, sheet size, mesh sizes and run report alongside derived results. Preserve failed and unresolved comparisons. For attribution, identify this candidate and its ZIP digest and cite the original sources linked in the relevant study.

**Open work.** The [slicer review](slicer.md) covers one demo profile. Independent physical validation still requires measured force, grip extension and local strains on reserved specimens. Linear buckling estimates cannot establish a safe load.

## Build the source archive

Run `bash scripts/verify.sh` and `.venv/bin/python scripts/release.py` from the source root. The builder reads the current working files in [the reviewed inventory](../scripts/release-files.txt), including listed files pending commit. Review changes to that list for each release. The archive excludes local runs, environments and Git metadata. It includes the curated demo bundle. ZIP entry order and timestamps are fixed. Rebuilding unchanged inputs on the reference environment should reproduce the ZIP in `dist/`. Compare with `cmp` and repeat the fresh-copy procedure above. Checksums detect changes relative to a trusted copy. They provide no publisher authentication.
