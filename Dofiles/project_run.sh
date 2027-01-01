#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 || ! "$1" =~ ^(live|selftest|managed)$ ]]; then
    echo 'Usage: bash Dofiles/project_run.sh selftest|live|managed' >&2
    exit 2
fi
cd "$(dirname -- "$0")/.."
export RUNNER_TEMP="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
# Send only the worker and its dependencies to the image builder.
context=$(mktemp -d "$RUNNER_TEMP/research-build.XXXXXXXX")
trap 'rm -rf -- "$context"' EXIT
if [[ "$1" == managed ]]; then
    python3 -B Dofiles/managed.py select "$context"
else
    cp Dofiles/project_analysis.py "$context/"
fi
cp Dofiles/{analysis.Dockerfile,requirements.txt,build_demo.py} "$context/"
docker build --iidfile "$context/worker.id" --file "$context/analysis.Dockerfile" "$context"
export RESEARCH_IMAGE
RESEARCH_IMAGE=$(cat "$context/worker.id")
python3 -I -B -c 'import sys,runpy; sys.path.insert(0,"Dofiles"); runpy.run_module("project_io",run_name="__main__")' "$1"
if [[ "$1" == selftest ]]; then
    # Reuse the self-test image with synthetic data and an in-memory Drive service only.
    python3 -B Dofiles/test_managed.py --docker -v
    if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
        python3 -I -B -c 'import sys,runpy; sys.path.insert(0,"Dofiles"); runpy.run_module("starter_check",run_name="__main__")'
    fi
fi
