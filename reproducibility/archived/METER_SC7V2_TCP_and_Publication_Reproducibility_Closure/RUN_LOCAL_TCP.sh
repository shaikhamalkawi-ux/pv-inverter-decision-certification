#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
if [ "$#" -ne 1 ]; then echo 'Usage: bash RUN_LOCAL_TCP.sh /path/to/new_output_directory'; exit 2; fi
python code/tcp_experiment.py --out "$1"
python code/verify_wire.py --run "$1" --fixture provenance/PRIVATE_FIXTURE.json
