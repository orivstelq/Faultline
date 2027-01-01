#!/usr/bin/env bash
# Run only on an authorized Linux Docker host. Never starts Docker Desktop.
set -euo pipefail
: "${FAULTLINE_DOCKER_APPROVED:?Explicit runtime approval required}"
test "$FAULTLINE_DOCKER_APPROVED" = 1
test "$(uname -s)" = Linux
: "${1:?Local Docker image tag built from verified narrow context}"
: "${2:?Directory containing effects.yaml and effects-policy.json}"
image=$1
examples=$(cd "$2" && pwd -P)
uid=$(id -u); gid=$(id -g); test "$uid" != 0
work=$(mktemp -d); work=$(cd "$work" && pwd -P)
mkdir -m 700 "$work/reports"
consumer="faultline-smoke-$(basename "$work")"; owned=""
cleanup(){ if [[ -n "$owned" ]]; then docker rm -f "$owned" >/dev/null; fi; }
trap cleanup EXIT
start(){
  cleanup; owned=""
  owned=$(docker run --detach --name "$consumer" --network none --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 "$image" demo --mode "$1" --port 8086)
  for attempt in $(seq 1 30); do if docker logs "$owned" 2>&1 | grep -q '127.0.0.1:8086'; then return; fi; sleep 0.2; done
  return 1
}
cli(){ docker run --rm --network "container:$owned" --user "$uid:$gid" --read-only --cap-drop ALL --security-opt no-new-privileges --pids-limit 128 --mount "type=bind,src=$examples,dst=/work,readonly" --mount "type=bind,src=$work/reports,dst=/reports" "$image" "$@"; }
start balanced
cli gate /work/effects-policy.json > "$work/reports/pass.json"
start compensated
set +e
cli gate /work/effects-policy.json > "$work/reports/fail.json"
code=$?
set -e
test "$code" = 3
start balanced
cli run /work/effects.yaml --report /reports/correct.json
test "$(stat -c %u "$work/reports/correct.json")" = "$uid"
test "$(stat -c %a "$work/reports/correct.json")" = 600
printf 'Runtime smoke evidence retained in the owned temporary directory.\n'
