#!/usr/bin/env bash
set -euo pipefail
if [[ $# -ne 6 ]]; then echo 'Usage: run_reproduce.sh PROJ7333 R18_ZIP DATA9069 DATA2107 R28V1_ZIP NEW_OUTPUT_DIR' >&2; exit 2; fi
BASE=$(cd "$(dirname "$0")" && pwd)
P7333=$(realpath "$1"); R18=$(realpath "$2"); D9069=$(realpath "$3"); D2107=$(realpath "$4"); R28=$(realpath "$5"); OUT=$(realpath -m "$6")
[[ ! -e "$OUT" ]] || { echo 'Output must not exist' >&2; exit 2; }
[[ $(sha256sum "$R28" | cut -d' ' -f1) == 7c3cc3cf60271a29037cfbc5636fef01692014e0b3c932a36376d5cc82663be4 ]]
mkdir -p "$OUT"/{code,provenance,results,audit,parent}
cp "$BASE/PROTOCOL.md" "$OUT/"; cp "$BASE/code/"*.py "$OUT/code/"; cp "$BASE/provenance/"* "$OUT/provenance/"
unzip -q "$R28" 'results/*_R0.npz' -d "$OUT/parent"
export OPENBLAS_NUM_THREADS=1
for S in 7333 9069 2107; do
 python "$OUT/code/fifo.py" --proj7333 "$P7333" --parent "$R18" --data9069 "$D9069" --data2107 "$D2107" --site "$S" | tee "$OUT/audit/fifo_${S}.log"
done
python "$OUT/code/verify_saved.py" --r28-results "$OUT/parent/results" | tee "$OUT/audit/verify.log"
python "$OUT/code/service_contract.py" | tee "$OUT/audit/contract.log"
