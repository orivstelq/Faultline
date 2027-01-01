#!/usr/bin/env bash
# Run phase 1 verification locally, preserving each run's evidence.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$(pwd -P)
mkdir -p .phase1-evidence
work=$(mktemp -d "$root/.phase1-evidence/verification.XXXXXXXX")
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
git diff --check
go build -o "$work/faultline" ./cmd/faultline
uv run --no-project --python 3.12 python scripts/smoke.py --binary "$work/faultline"
uv run --no-project --python 3.12 python scripts/phase1_demo.py "$work/faultline" "$work/demo"
uv sync --project examples/durable-consumer --locked --python 3.12
mkdir "$work/consumer"
cp examples/durable-consumer/{pyproject.toml,uv.lock,consumer.py,model.py,migration.sql,test_model.py,verify.py} "$work/consumer/"
cp "$work/faultline" "$work/consumer/faultline"
fixture_python="$root/examples/durable-consumer/.venv/bin/python"
(
  cd "$work/consumer"
  "$fixture_python" test_model.py
  "$fixture_python" verify.py --binary ./faultline --evidence "$work/postgres"
  "$fixture_python" verify.py --binary ./faultline --mode correct > "$work/required-correct.json"
  set +e
  "$fixture_python" verify.py --binary ./faultline --mode compensated > "$work/required-compensated.json"
  gate_status=$?
  set -e
  test "$gate_status" = 3
  printf 'Required candidate exit %s (compensated)\n' "$gate_status"
)
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/build.py
uv run --no-project --python 3.12 --with-requirements site/requirements.txt python site/check.py
printf 'Phase 1 verification passed\n'
