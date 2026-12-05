"""Fail if any notebook is invalid JSON.

Cell outputs are allowed: the notebooks keep their results for the report
appendix.
"""

import sys
from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]
bad = []
for path in sorted(ROOT.rglob("*.ipynb")):
    if ".ipynb_checkpoints" in path.parts:
        continue
    try:
        nb = nbformat.read(path, as_version=4)
        nbformat.validate(nb)
    except Exception as exc:  # noqa: BLE001
        bad.append(f"{path.relative_to(ROOT)}: invalid notebook ({exc})")
        continue

for line in bad:
    print(line)
sys.exit(1 if bad else 0)
