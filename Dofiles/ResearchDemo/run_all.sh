#!/usr/bin/env bash
# Internal solver stage. Use run.sh to prepare and validate an isolated working copy.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f Dofiles/model.m || ! -f Raw_data/parameters.json ]]; then
  echo 'Use run.sh with an empty destination.' >&2
  exit 2
fi
mkdir -p Temp_files/cache Temp_files/matplotlib
export XDG_CACHE_HOME="$PWD/Temp_files/cache" MPLCONFIGDIR="$PWD/Temp_files/matplotlib"
export TMPDIR="$PWD/Temp_files" OCTAVE_HISTFILE="$PWD/Temp_files/octave_history"
exec > >(tee Temp_files/run.log) 2>&1
export PYTHONDONTWRITEBYTECODE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ -r /proc/cpuinfo ]] && grep -qw avx2 /proc/cpuinfo && grep -qw fma /proc/cpuinfo; then
  export OPENBLAS_CORETYPE=Haswell
fi
octave-cli --no-init-file --no-history -q --eval 'pkg load statistics; pkg load optim; disp(version)'
echo "${GITHUB_SHA:-local}" > Temp_files/version.txt
python -V >> Temp_files/version.txt
echo "OpenBLAS ${OPENBLAS_CORETYPE:-automatic}; threads=$OPENBLAS_NUM_THREADS" >> Temp_files/version.txt
octave-cli --version >> Temp_files/version.txt
octave-cli --no-init-file --no-history -q --eval 'disp(version)' > Temp_files/octave-version.txt
octave-cli --no-init-file --no-history -q --eval 'pkg list' > Temp_files/octave-packages.txt
# Record package versions without including local paths or direct-install URLs.
python - <<'PYTHON' > Temp_files/packages.txt
from importlib.metadata import version
from pathlib import Path
for entry in Path('Dofiles/requirements.txt').read_text().splitlines():
    name = entry.split("==")[0]
    print(f"{name}=={version(name)}")
PYTHON
octave-cli --no-init-file --no-history -q Dofiles/model.m
python Dofiles/check.py
python Dofiles/redraw.py
python Dofiles/verify_environment.py
