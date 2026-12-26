#!/usr/bin/env bash
set -euo pipefail
base=$(dirname -- "$(realpath -- "$0")")
exec python3 -B "$base/src/remote.py" "$@"
