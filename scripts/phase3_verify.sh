#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd -P)
mkdir -p .phase3-evidence
work=$(mktemp -d "$root/.phase3-evidence/verification.XXXXXXXX")
exec > >(tee "$work/verification.log") 2>&1
printf 'Evidence directory %s\n' "$work"
git rev-parse HEAD
go version
uv --version
node --version
postgres --version
df -h .
test -z "$(gofmt -l cmd internal)"
go mod verify
go vet ./...
go test -count=1 ./...
go test -race -count=1 ./...
GOOS=js GOARCH=wasm go vet ./cmd/faultline-browser
git diff --check
# Build comparable local source binaries using the same release flags.
mkdir "$work/baseline-source"
git archive f0ccdd8118853dd10cd375397067eab32081496c | tar -xf - -C "$work/baseline-source"
(cd "$work/baseline-source" && CGO_ENABLED=0 go build -trimpath -buildvcs=false -ldflags='-s -w -buildid=' -o "$work/baseline" ./cmd/faultline)
CGO_ENABLED=0 go build -trimpath -buildvcs=false -ldflags='-s -w -buildid=' -o "$work/candidate" ./cmd/faultline
uv run --no-project --python 3.12 python scripts/smoke.py --binary "$work/candidate"
uv run --no-project --python 3.12 python scripts/phase2_bundle.py "$work/candidate" "$work/public-bundle"
if [[ -n "${FAULTLINE_PHASE3_COST_EVIDENCE:-}" ]]; then
  cost=$(cd "$FAULTLINE_PHASE3_COST_EVIDENCE" && pwd -P)
  python3 - "$cost" "$work" <<'PY'
import hashlib,json,sys
from pathlib import Path
cost,work=map(Path,sys.argv[1:]);expected=json.loads((cost/'binary-identities.json').read_text())
assert all(hashlib.sha256((work/name).read_bytes()).hexdigest()==digest for name,digest in expected.items())
assert not json.loads((cost/'scale-summary.json').read_text())['anomalies']
assert (cost/'component-summary.json').is_file()
print('Reused predeclared cost run on byte-identical baseline and candidate executables')
PY
else
  cost="$work/cost"
  uv run --no-project --python 3.12 python scripts/phase3_bench.py "$work/baseline" "$work/candidate" "$work/baseline-source" "$cost"
  python3 - "$work" <<'PY'
import hashlib,json,sys
from pathlib import Path
work=Path(sys.argv[1]);(work/'cost/binary-identities.json').write_text(json.dumps({n:hashlib.sha256((work/n).read_bytes()).hexdigest() for n in ('baseline','candidate')},indent=2)+'\n')
PY
fi
printf '%s\n' "$cost" > "$work/cost-location.txt"
# Browser and package operations run sequentially after measurements.
uv run --no-project --python 3.12 python scripts/phase3_triage.py "$work/baseline" "$work/candidate" "$cost" "$work/cost-triage"
uv run --no-project --python 3.12 --with 'playwright==1.66.1' python scripts/phase3_browser_cost.py "$work/baseline" "$work/candidate" "$cost" "$work/browser-cost"
uv run --no-project --python 3.12 python scripts/phase3_package.py "$work/packaging"
uv run --no-project --python 3.12 python scripts/phase3_adopt.py "$work/packaging/archives" "$work/baseline" "$work/adoption"
# Confirm the native archived executable is byte-identical to the measured candidate.
python3 - "$work" <<'PY'
import hashlib,sys
from pathlib import Path
w=Path(sys.argv[1]); installed=list((w/"adoption/install-first").glob("*/faultline")); assert len(installed)==1
assert hashlib.sha256(installed[0].read_bytes()).digest()==hashlib.sha256((w/"candidate").read_bytes()).digest()
print("Native archive binary matches measured candidate")
PY
uv run --no-project --python 3.12 python scripts/phase3_matrix.py "$work/baseline" "$work/candidate" "$work/baseline-source" "$work/adoption" "$cost" "$work/matrix"
if [[ -n "${FAULTLINE_PREVIOUS_ARCHIVES:-}" ]]; then
  previous=$(cd "$FAULTLINE_PREVIOUS_ARCHIVES" && pwd -P)
  (cd "$work/baseline-source" && uv run --no-project --python 3.12 python scripts/inspect_archives.py --public "$previous")
fi
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/build.py
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/check.py
uv run --no-project --python 3.12 --with 'playwright==1.66.1' python scripts/phase2_browser.py "$work/candidate" "$work/browser"
printf 'Phase 3 verification passed\n'
