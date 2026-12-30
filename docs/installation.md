# Installation and platform checks

Use the project root of a fresh checkout or extracted candidate. Install uv first. Node 22 is needed for the JavaScript tests. No Node installation is required for normal dashboard use. The release verification environment uses uv 0.14.0 and CPython 3.14.9. The project declares Python 3.11 or later. Release replay checks use the reference interpreter.

| Platform | Evidence |
|---|---|
| Ubuntu 24.04 x86-64 | Full local suite, clean archive replay and Chromium dashboard check |
| Windows x64 | Native installation, CLI preview and 36 smoke tests passed on GitHub Actions |
| macOS Apple Silicon | Native installation, CLI preview and 36 smoke tests passed on GitHub Actions |

## Ubuntu

Install the system GLU runtime if missing. On Ubuntu the package is `libglu1-mesa`. Run the commands below in Bash. The full [release procedure](release.md) also requires Bash, coreutils and unzip.

## Windows and macOS

Use PowerShell in the project root on Windows, or Terminal on macOS. Use the native architecture listed above. Keep separate virtual environments on each OS. The commands below use uv to select the environment without shell activation. If native Gmsh fails to load, capture the complete error, OS version and architecture before reporting it.

## Common smoke test

```sh
uv sync --locked --python 3.14.9
uv run --locked python -m auxetic --preview reference.png
uv run --locked python -m pytest -q tests/test_project.py tests/test_dashboard.py tests/test_inputs.py
uv run --locked python -m auxetic.dashboard
```

Use an unused preview filename. Confirm that the PNG shows a connected sheet and that the tests pass. Open [the local dashboard](http://127.0.0.1:5050), run an optimization and inspect Verification. Stop the server with Ctrl+C. If the port is occupied, close the other local server first.

The [workflow](../.github/workflows/verify.yml) runs the smoke tests without launching a persistent server. It checks the Flask routes locally. Only the Linux job requires byte-identical reference STL output. The hosted jobs run on pushes and pull requests. There is no deployment step.
