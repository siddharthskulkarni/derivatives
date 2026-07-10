#!/usr/bin/env bash
set -euo pipefail

python3 -m pip install -U pip
python3 -m pip install -e '../datasets[data]'
python3 -m pip install -e '.[dev,data,models,viz,tableau]'

python3 -m ruff check derivatives tests
python3 -m pytest
python3 -m build
