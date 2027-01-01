# Faultline standalone quickstart

Run these commands from the extracted archive directory. The executable, license, and example scenarios are included.

## Check the executable and plan

Use these commands on Linux.

```sh
./faultline version
./faultline help
./faultline plan examples/seeded-delays.yaml
```

Use PowerShell on Windows.

```powershell
.\faultline.exe version
.\faultline.exe help
.\faultline.exe plan examples/seeded-delays.yaml
```

Planning makes zero target connections. Windows binaries are unsigned and may be blocked by application controls. For macOS, install from source with `go install github.com/orivstelq/faultline/cmd/faultline@v0.2.0`. Follow your local policy for either platform.

## Run a demo and inspect its result

In one terminal, start the fixed backend.

```sh
./faultline demo --mode fixed --port 8082
```

In a second terminal in the archive directory, run the scenario from a fresh demo and save a report.

```sh
report_dir=$(mktemp -d "${TMPDIR:-/tmp}/faultline-reports.XXXXXXXX")
report_dir=$(cd "$report_dir" && pwd -P)
./faultline run examples/duplicate-fixed.yaml --report "$report_dir/run.json"
./faultline ui --report "$report_dir/run.json"
```

A fresh fixed demo returns `PASS` / exit `0` after receiving two events and creating one order. To see the failing invariant, start `./faultline demo --mode buggy --port 8081` and run `examples/duplicate-buggy.yaml` against it. A fresh buggy demo returns `FAIL` / exit `3` and creates two orders.

`--report` requires a new path in a safe existing directory. It refuses to overwrite a file or follow symlink components. On macOS, `/tmp` is a symlink. The physical path from `pwd -P` avoids that alias. Choose a private directory under a trusted parent. Use a new report filename for each run.

On Windows, start the demo with `.\faultline.exe demo --mode fixed --port 8082` in a separate terminal. Atomic `--report` publication is unavailable on Windows. This PowerShell 7 example saves UTF-8 JSON without a byte order mark. Use a fresh filename in a private directory.

```powershell
.\faultline.exe run examples/duplicate-fixed.yaml --format json | Set-Content -Encoding utf8NoBOM run.json
.\faultline.exe ui --report run.json
```

`Set-Content` can overwrite an existing file. When the inspector starts, open its printed loopback address. Stop the demo and inspector with Ctrl+C.

## Investigate a business-state change

Start `./faultline demo --mode inventory --port 8084`. Use the private report directory above. Run `./faultline run examples/inventory.yaml --report "$report_dir/base.json"` in another terminal. Stop the demo and start a fresh instance with `--mode oversell` on the same port. Repeat the run with a new filename `candidate.json`. Expect exit 3 despite successful HTTP responses. Compare with `./faultline diff "$report_dir/base.json" "$report_dir/candidate.json"`.

For a separate exercise, start `./faultline demo --mode fulfillment --port 8085` and run `./faultline run examples/fulfillment.yaml`. A fresh `stalled` backend leaves completion unresolved, normally reaching the eight-sample limit and exiting 1. Use the Windows JSON capture method above where needed. Use fictional, isolated data throughout.

## Unpublished 0.3 candidate archives

Candidate archives also contain the reviewed synthetic effects policy and two independent consumer examples. After checking the candidate archive against its separately reviewed SHA-256 manifest, extract to a fresh directory. Use the supplied binary locally without replacing an installed release. A macOS candidate archive is unsigned/unnotarized and is only a local qualification artifact. macOS stable source installation above remains the rollback path.

```sh
node examples/lifecycle-consumer/run.mjs --binary ./faultline --case double-drop
node examples/lifecycle-consumer/run.mjs --binary ./faultline --case correct
```

Execute individually. The candidate should return 3 then 0. For Python/PostgreSQL use `FAULTLINE_BINARY=/absolute/path/to/faultline examples/team-ci/run.sh --candidate-mode compensated` against an isolated local cluster. Native PostgreSQL, uv and Python 3.12 are required for that fixture. No Go development checkout is needed. Use `faultline gate-report` to inspect a saved decision. Windows must use JSON stdout for report capture; the Unix PostgreSQL harness and Unix shell template require a compatible host. Native Windows archive qualification is a separate check.
