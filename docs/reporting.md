# Structured reports and replay

```text
faultline run <scenario> [--dry-run] [--format text|json] [--report FILE]
faultline plan <scenario> [--format text|json] [--report FILE]
faultline replay <scenario> --from REPORT [--format text|json] [--report FILE]
```

Run and replay default to text. Plan defaults to JSON and makes zero network connections. A plan is a report with execution outcome `planned`, exit code 0, and every delivery and assertion unattempted or unevaluated. The existing text dry run retains its redacted preview. JSON dry run produces the same report as plan.

Text output uses aligned summary records and a delivery table. Fields ending in `_ns` are integer nanoseconds. The `dispatch` and `complete` columns are client observation ranks. Their offsets are relative to run start. A dash in the dispatch column denotes an unattempted delivery. A dash in `http_status` means no HTTP status was confirmed. The text preview omits scenario URLs and redacts input values. Use JSON for automated consumption.

JSON stdout contains one report per execution that reaches the planner or engine and produces an outcome, including handled cancellation and delivery failure. Usage, input, and output diagnostics go to stderr. The report's exit code describes the execution. An output failure makes the process return 1 and can prevent one of the requested outputs from being delivered. The CLI publishes the file before writing stdout.

On Unix, `--report` stages the report with mode 0600 and atomically links the complete file under a new name in its destination directory. The directory must already exist, support hard links, have no symlink components, and be protected against other users replacing directory entries. A directory writable by group or others must have the sticky bit set. Existing files, symlinks (including dangling symlinks), and nonregular entries are refused. Concurrent publication to the same name leaves the first file in place. Use a directory and its parents whose owners you trust. Windows refuses `--report` because Unix mode bits cannot establish a private Windows ACL. Capture JSON stdout in UTF-8 instead.

## JSON schema v1

See the [JSON Schema](report-schema-v1.json) and [example report](report-example.json). All named fields are required. Report, planner, and Faultline versions describe the format, scheduling algorithm, and CLI build version respectively. The CLI build version is informational.

- All timings are integer nanoseconds. The seed is either a canonical decimal string holding the full unsigned 64-bit value or null.
- Schedule entries and delivery observations share one-based sequence numbers. An entry's ID is its one-based position before shuffling. Deliveries appear in plan order. An unattempted row uses `attempted: false`, `status_check: "not_evaluated"`, empty error code, and zero observations. Status 0 means no confirmed response status.
- Assertions use one-based IDs in scenario declaration order. Outcomes are `matched`, `mismatch`, `missing`, and `not_evaluated`. Unevaluated rows remain present when verification is skipped or interrupted.
- The report includes counts, response status codes, timings, and fixed error codes. It omits target and request configuration, assertion paths and values, response bodies, raw errors, and content fingerprints.

## Replay

Supply the original YAML separately. Replay validates the scenario with the current safety policy, imports at most 2 MiB of strict JSON from a regular file, checks the report schema and planner versions, and compares the regenerated plan with saved metadata. The comparison covers normalized schedule inputs (worker count, batch waits, order, seed, delay mode, and jitter bound), and each derived sequence, event ID, batch, and delay. The current YAML supplies every byte of request configuration. Replay cannot authenticate unrelated scenario content or identify changes to bodies, credentials, targets, timeouts, or assertions that leave scheduling unchanged.

Reports are unauthenticated and serve as schedule checks. The importer checks timing ranks, batch spread, and whether the recorded peak is consistent with the observations. When timestamps tie, multiple event orders are possible. Client timing, network order, and resulting service state may vary between runs even when the schedule is identical.

## JSON reports and replay

On Unix, `--report` atomically publishes a new report and refuses to overwrite an existing file. Choose a private existing directory with a physical path and trusted parents. On macOS, `/tmp` is a symlink to `/private/tmp`; `--report` rejects path components containing symlinks. Resolve the temporary directory with `pwd -P` as shown below.

Start a fresh `race-fixed` demo on port 8083 before the initial run and restart it before replay to reset state.

```sh
report_dir=$(mktemp -d "${TMPDIR:-/tmp}/faultline-reports.XXXXXXXX")
report_dir=$(cd "$report_dir" && pwd -P)
./faultline run examples/seeded-delays.yaml --format json --report "$report_dir/run.json"
./faultline replay examples/seeded-delays.yaml --from "$report_dir/run.json"
./faultline ui --report "$report_dir/run.json"
```

On Windows, atomic `--report` publication is unavailable. Capture `--format json` stdout as UTF-8 without a byte order mark to a fresh file in a private directory. Shell redirection has its own overwrite behavior. The replayed schedule is reproducible. Server behavior, network arrival order, and observed timing can vary.

## Inspect a report locally

```sh
./faultline ui [--report FILE] [--port PORT] [--open]
```

Open the printed `http://127.0.0.1:PORT/` address, then choose or drop a Faultline JSON report. To load a report at launch, use `./faultline ui --report run.json`. The default port is 0, which asks the OS to choose an available port. Pass `--open` to request browser launch. Press Ctrl+C to stop.

The inspector shows execution and verification separately, with an interactive timeline of **client** observations, a delivery table, assertion results, the plan, and copyable JSON. Use arrow keys to move between tabs and between timeline intervals. The browser can validate reports up to 2 MiB. It can only read a startup report that you explicitly supplied and validate the files you select. The UI stays on loopback, makes no external requests, and cannot run or replay a scenario.

## Version 2 and migration

The [v2 JSON Schema](report-schema-v2.json) specifies structure. The Go importer additionally enforces canonical integers, unique keys and public IDs, valid Unicode, depth, timing, counts, roles, evidence consistency and exit semantics. Old scenarios retain v1 automatically. The YAML version and planner remain 1. Use the [extended contract](architecture.md#extended-invariants-and-completion) to opt in. Consumers that only accept v1 should upgrade before adopting the new operators. No lossy downgrade flag is provided.

In v2 every assertion adds `operator` and `role`. The optional `public_id` is distinct from the numeric declaration position. V2 adds a required `evidence` object.

| Field | Meaning |
|---|---|
| `public_scenario` | Optional, explicitly supplied public identifier. |
| `attempts` | Verification GET exchanges started by the engine, 0–8. No claim of server receipt. |
| `samples` | Valid parsed documents processed before timeout, 0–8. Reaching the numeric limit can leave an unevaluated suffix. |
| `first_sample_ns`, `last_sample_ns` | Monotonic offsets from run start, recorded after sample evaluation. Null with zero samples. A single sample has identical offsets. No individual intermediate timestamps are implied. |
| `state_reason` | Fixed state classification retained even when a status mismatch overrides the verdict. Includes `sample_limit`, `settle_timeout` and `numeric_limit`. |

HTTP and assertion rows describe the terminal evaluation. When waiting expires, they retain the preceding pending sample. A failed final GET can leave earlier successful sample counts and unevaluated rows. Rows do not record full observation history. A completion mismatch means pending at that sample. Only a violated invariant or configured delivery status causes FAIL. The inspector classifies missing, skipped, unresolved or interrupted evidence as incomplete, with a separate not-evaluated state for plans or completed unchecked runs. A failed assertion with valid evidence can be complete. V1 sample counts, timing and labels remain unavailable. A masked v1 state result can have unknown completeness.

Public identifiers appear in JSON, investigation views and applicable exports. V2 text summaries include per-assertion metadata and verification observations. Dry-run text stays redacted. Avoid names, tokens, sensitive references or customer data even if syntactically legal. Identifiers are unauthenticated correspondence hints. Plan replay ignores identity fields, operands and verification policy. Replay cannot reproduce service behavior.

## Diff and summary JSON version 1

`diff` returns `version`, `base`, `candidate`, `schedule_equal`, `warnings`, `change` and `assertions`. Overviews carry report schema, optional scenario and evidence, execution, verification verdict, reason, completeness, counts and nullable last client completion offset in ns. Compare counts directly. Each assertion pair has a match classification and nullable base and candidate rows. Output follows base order, then unmatched candidate order. No automatic positional mapping is used. Without IDs the rows are uncertain. Missing counterparts are unmatched. Matching public IDs align only within nonconflicting scenarios. Different roles or operators are incompatible.

Different plans, conflicting public scenarios, plan versus execution, or incompatible matched operators/roles yield `incompatible`. An observed PASS ↔ FAIL transition between completed runs with equal plans, identical explicit scenario IDs and no uncertain or unmatched rows yields `observed_improvement` or `observed_degradation`. Other changes in the compared aggregates, sample counts, assertion outcomes, versions or correspondence yield `changed_evidence`. Uncertain correspondence alone is sufficient for that classification, even on two legacy reports with identical counts. `unchanged` concerns only these compared fields. Individual delivery status codes and timing changes are outside that classification. Timing is descriptive and no result establishes causation.

`summarize` returns `version`, aggregate `verdict`, validated `reports` in input order, `failed`, `incomplete`, `not_evaluated` counts and an `incompatible` array of excluded input positions. Each report counts at most once per category. The aggregate is a collection of independent runs, so distinct schedules and scenarios are permitted. See [exit status and export rules](cli.md#offline-investigation).

### Reinspect the supplied evidence

The [inventory](fixtures/inventory.json), [oversell](fixtures/oversell.json), [fulfillment](fixtures/fulfillment.json) and [stalled](fixtures/stalled.json) files are genuine compact results from the RC qualification. They correspond to the historical engineering screenshots. From a checkout, use `./faultline diff docs/fixtures/inventory.json docs/fixtures/oversell.json` or start `./faultline ui --report docs/fixtures/fulfillment.json` and compare with `stalled.json`. No running demo is required.

## Policy decisions

The [required gate](gate.md) creates a new decision document containing fresh redacted report v2 observations. Existing reports remain investigation artifacts and can be read by diff and summarize. The private reviewed scenario definitions supply the gate contract.

## Browser investigation

The static browser workbench uses the same Go report validator, decision importer and comparison core compiled to WebAssembly. It can open local report v1/v2 and gate decision v1 files, select embedded reports, compare two validated reports, inspect exact JSON, cancel and reset. Validation and comparison occur in a worker in browser memory. The site fetches its own validator assets and explicitly selected public synthetic examples. Local files are never uploaded or persisted by the workbench. No scenario can run through the browser interface.

The static workbench accepts reports up to 2 MiB and gate decisions up to 32 MiB. Unsupported versions and malformed documents are rejected. The public paired example has two equal 12-delivery successful HTTP totals and two different effect outcomes. Its known synthetic implementation duplicates A and drops B. The reports themselves contain outcomes, not actual business values. Timeline offsets remain client observations.
