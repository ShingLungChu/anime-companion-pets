#!/usr/bin/env bash
set -euo pipefail
provider=preview
if [[ $# -gt 0 && "$1" != --* ]]; then
  provider="$1"
  shift
fi
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$script_dir/start_companion.py" --provider "$provider" "$@"
