#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)
fixture="$here/durable-consumer"
if [[ ! -d "$fixture" ]]; then fixture="$here/../durable-consumer"; fi
if [[ -n "${FAULTLINE_BINARY:-}" ]]; then
  binary=$(cd "$(dirname "$FAULTLINE_BINARY")" && pwd -P)/$(basename "$FAULTLINE_BINARY")
else
  : "${FAULTLINE_ARCHIVE:?Provide a verified archive or local FAULTLINE_BINARY override}"
  binary_dir=$(mktemp -d "${TMPDIR:-/tmp}/faultline-binary.XXXXXXXX")
  trap 'rm -f -- "$binary_dir/faultline"; rmdir -- "$binary_dir"' EXIT
  binary="$binary_dir/faultline"
  uv run --no-project --python 3.12 python "$here/bootstrap.py" --pin "$here/pin.json" --archive "$FAULTLINE_ARCHIVE" --output "$binary"
fi
uv run --project "$fixture" --locked --python 3.12 python "$fixture/team.py" --binary "$binary" "$@"
