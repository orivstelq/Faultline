#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd -P)
mkdir -p .faultline-final-evidence
work=$(mktemp -d "$root/.faultline-final-evidence/verification.XXXXXXXX")
printf 'Final evidence directory %s\n' "$work"
exec > >(tee "$work/verification.log") 2>&1
test -z "$(gofmt -l cmd internal sdk examples/sdk-consumer)"
# Include new files in whitespace and mode checks without changing the real index.
GIT_INDEX_FILE="$work/source-check.index" git read-tree HEAD
GIT_INDEX_FILE="$work/source-check.index" git add -A
GIT_INDEX_FILE="$work/source-check.index" git diff --cached --check HEAD
GIT_INDEX_FILE="$work/source-check.index" git write-tree > "$work/source-tree.txt"
bash scripts/phase3_verify.sh | tee "$work/core.log"
core=$(sed -n 's/^Evidence directory //p' "$work/core.log" | head -1)
test -n "$core"
printf '%s\n' "$core" > "$work/core-location.txt"
uv run --no-project --python 3.12 python scripts/final_mcp_sdk.py "$core/candidate" "$work/mcp-sdk"
uv run --no-project --python 3.12 python scripts/final_distribution.py "$core/packaging/archives" "$core/candidate" "$core/baseline" "$work/distribution"
uv run --no-project --python 3.12 --with 'playwright==1.66.1' python scripts/final_browser.py "$core/candidate" "$work/homepage"
printf 'Final local verification passed\n'
