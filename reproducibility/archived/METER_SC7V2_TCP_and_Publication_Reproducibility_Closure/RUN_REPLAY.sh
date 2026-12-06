#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
python code/verify_wire.py --run results/tcp_run --fixture provenance/PRIVATE_FIXTURE.json
python code/verify_wire.py --run results/tcp_repeat --fixture provenance/PRIVATE_FIXTURE.json
python code/verify_cutoff.py
