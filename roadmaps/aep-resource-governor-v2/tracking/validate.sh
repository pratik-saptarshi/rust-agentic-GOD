#!/usr/bin/env bash
# Consolidated validation for the roadmap-to-beads tracking package.
# Bytecode is disabled everywhere so no __pycache__ can enter the package.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export PYTHONDONTWRITEBYTECODE=1

echo "[1/7] generate bead graph"
python3 -B build_beads.py

echo "[2/7] bead lint"
python3 -B lint_beads.py --report validation-report.json --markdown validation-report.md

echo "[3/7] bead mutation self-test"
python3 -B lint_beads.py --self-test

echo "[4/7] bead unit tests"
python3 -B -m unittest test_beads.py -v

echo "[5/7] GitHub sync unit tests"
python3 -B -m unittest test_sync_github.py -v

echo "[6/7] parent roadmap lint"
python3 -B ../matrix/lint_roadmap.py --report "$SCRIPT_DIR/validation-parent-roadmap-report.json"

echo "[7/7] parent roadmap self-test"
python3 -B ../matrix/lint_roadmap.py --self-test

echo "validation: PASS"
