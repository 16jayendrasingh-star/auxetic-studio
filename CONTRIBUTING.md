# Contributing

Start with [installation](docs/installation.md) and the [model definition](docs/theory.md). Keep a change focused on one observable behavior. Describe the problem, a minimal reproduction and the before and after results. Include operating system, Python and uv versions for installation issues. Remove identifying paths and private measurements from examples.

## Development checks

From a synchronized Linux checkout with Node 22 and Ruff 0.17.8 available, run

```bash
ruff check .
bash scripts/verify.sh
git diff --check
```

Use `.venv/bin/python -m pytest -q tests/test_inputs.py` for a quick validation check or `node --test tests/gauge.test.mjs` for browser calculations. Run the full checks before proposing a merge. For UI changes, inspect a fresh run, a saved run, downloads and a narrow viewport. Report any untested platform or failed check.

## Design conventions

- Use mm, N, MPa and degrees. Keep geometry, mechanics, search and export separate. In the dashboard, run Gmsh work in a spawned process.
- Add a regression for a bug and a physical or analytical check for new mechanics. Record unresolved meshes and failed searches. A passing simulation cannot establish measured accuracy.
- Keep optional studies separate from nominal acceptance. Change the cache version if the equations or solver assumptions change. Verify that older results are excluded from direct and bundled downloads.
- Preserve the training snapshot and historical evidence. For a justified revision, identify its provenance and show the numerical change. Never commit private raw measurements, local runs, environments or credentials.
- Update [the explicit inventory](scripts/release-files.txt) for intended additions and removals. Keep paths sorted in byte order. The reference CI job compares it with tracked files. Review the list before building a [source archive](docs/release.md).

Run the verification workflow on proposed changes. The workflow has read-only permissions and no deployment step.
