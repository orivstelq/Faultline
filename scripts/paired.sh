#!/bin/sh
# Usage: sh scripts/paired.sh /path/to/disposable-tag-export /new/output
set -eu
base=$(cd "$1" && pwd -P)
mkdir "$2"
out=$(cd "$2" && pwd -P)
root=$(pwd -P)
export CGO_ENABLED=0 GOTOOLCHAIN=local
go version > "$out/toolchain.txt"
for pkg in report execute; do
  test ! -f "$base/internal/$pkg/bench_test.go" || cmp "internal/$pkg/bench_test.go" "$base/internal/$pkg/bench_test.go"
  if test ! -f "$base/internal/$pkg/bench_test.go"; then
    cp "internal/$pkg/bench_test.go" "$base/internal/$pkg/"
  fi
done
measure() {
  cd "$1"
  go test -run '^$' -bench '^(BenchmarkWorkbench|BenchmarkNested|BenchmarkTyped)$' \
    -count=1 -benchmem -benchtime=150ms ./internal/report ./internal/execute >> "$out/$2.txt"
}
i=1
while [ "$i" -le 10 ]; do
  if [ $((i % 2)) -eq 1 ]; then
    measure "$base" base
    measure "$root" candidate
  else
    measure "$root" candidate
    measure "$base" base
  fi
  i=$((i+1))
done
cd "$root"
go test ./internal/report -run '^$' -bench '^BenchmarkCompare$' -benchmem -count=5 -benchtime=150ms > "$out/compare.txt"
