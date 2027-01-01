#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd -P)
mkdir -p .phase2-evidence
work=$(mktemp -d "$root/.phase2-evidence/verification.XXXXXXXX")
exec > >(tee "$work/verification.log") 2>&1
printf 'Evidence directory %s\n' "$work"
git rev-parse HEAD
go version
uv --version
postgres --version
df -h .
test -z "$(gofmt -l cmd internal)"
go vet ./...
go test -count=1 ./...
go test -race -count=1 ./...
GOOS=js GOARCH=wasm go vet ./cmd/faultline-browser
git diff --check
go build -o "$work/faultline" ./cmd/faultline
uv run --no-project --python 3.12 python scripts/smoke.py --binary "$work/faultline"
uv run --no-project --python 3.12 python scripts/phase2_bundle.py "$work/faultline" "$work/public-bundle"
for fixture in compensated barrier scheduler; do
  set +e
  "$work/faultline" reduce --fixture "$fixture" > "$work/reduce-$fixture.json"
  status=$?
  set -e
  if [[ "$fixture" = scheduler ]]; then test "$status" = 0 || test "$status" = 4; else test "$status" = 0; fi
  printf 'Reduction %s exit %d\n' "$fixture" "$status"
done
uv sync --project examples/durable-consumer --locked --python 3.12
uv run --project examples/durable-consumer --locked --python 3.12 python examples/durable-consumer/test_model.py
uv run --project examples/durable-consumer --locked --python 3.12 python examples/durable-consumer/verify.py --binary "$work/faultline" --evidence "$work/phase1-postgres"
python3 examples/team-ci/copy_template.py "$work/consumer"
cp "$work/faultline" "$work/consumer/faultline"
(
  cd "$work/consumer"
  set +e
  FAULTLINE_BINARY="$work/consumer/faultline" ./run.sh --candidate-mode compensated
  status=$?
  set -e
  test "$status" = 3
  FAULTLINE_BINARY="$work/consumer/faultline" ./run.sh --candidate-mode correct --artifacts corrected
  uv run --project durable-consumer --locked --python 3.12 python durable-consumer/test_team.py "$work/consumer/faultline" "$work/team-cases" "$work/consumer/bootstrap.py"
)
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/build.py
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/check.py
uv run --no-project --python 3.12 --with 'playwright==1.66.1' python scripts/phase2_browser.py "$work/faultline" "$work/browser"
printf 'Phase 2 verification passed\n'
