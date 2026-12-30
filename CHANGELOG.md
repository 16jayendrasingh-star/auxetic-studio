# Changelog

## 0.1.0-rc3

- Width studies now follow the exact report. Tensile curves follow the mesh field and report. Both check solver versions and stored data integrity. Old cache files remain untouched. Run each study again to include it in new downloads.
- Run history skips malformed summaries and lists affected folders. The CLI rejects invalid parameters before solving. CLI and dashboard exports share staging and publish a run directory only after all files succeed.
- Added Linux verification and native installation jobs, the [platform guide](docs/installation.md), [equations](docs/theory.md), [citation metadata](CITATION.cff) and a [dashboard recording](docs/demo.gif).
- No change to nominal acceptance or the reference geometry. Independent physical testing remains open.

## 0.1.0-rc2

Added the [PrusaSlicer review](docs/slicer.md), a [prospective lab record](docs/specimen-study.md) and the MIT license for original code and documentation.

## 0.1.0-rc1

Added the reproducible source archive, checksums, clean CLI replay and release evidence checks. Damaged binary STL lengths are rejected before parsing.
