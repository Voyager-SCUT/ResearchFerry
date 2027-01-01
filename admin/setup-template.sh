#!/usr/bin/env bash
# No arguments only describes the operation. No credentials or project IDs are bundled.
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd -P)"
exec python3 -B "$here/start.py" "$@"
