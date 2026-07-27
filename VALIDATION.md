# Validation record

Validation performed in the artifact-generation environment:

- `python -m compileall -q src tests`: passed.
- `PYTHONPATH=src pytest -q`: 7 tests passed.
- Tested algorithmic modules: CIE Lab conversion, nearest-palette mapping, image conversion constraints, K-Means palette extraction, grid palette order, project round-trip, JSON/CSV palette round-trip.

The generation environment does not provide a PySide6 wheel, so the graphical window was not launched here. The project is intended to be installed and smoke-tested on Windows with Python 3.11 or 3.12 using the included `run.bat` and `build_exe.ps1` scripts.
