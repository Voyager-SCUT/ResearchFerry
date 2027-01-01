#!/usr/bin/env bash
# Run the self-contained example from either the template or its six-directory release.
set -euo pipefail
if (( $# < 1 || $# > 2 )); then
    echo 'Usage: bash run.sh /absolute/empty-output [/absolute/parameters.json]' >&2
    exit 2
fi
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset PYTHONOPTIMIZE
if [[ -r /proc/cpuinfo ]] && grep -qw avx2 /proc/cpuinfo && grep -qw fma /proc/cpuinfo; then
    export OPENBLAS_CORETYPE=Haswell
fi
python -B "$(dirname -- "$0")/bundle.py" "$@"
