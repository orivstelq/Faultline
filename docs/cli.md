# Faultline CLI

`faultline help <command>` or `faultline <command> --help` shows command-specific usage for `run`, `plan`, `replay`, `demo`, `ui`, `diff`, `summarize` and `gate`. The top-level help and version commands also accept `--help` and `--version`.

| Flag | Behavior |
| --- | --- |
| `--dry-run` | Validate and plan a run without connecting. Text prints a redacted preview. JSON produces the same report as `plan`. |
| `--format text\|json` | Choose stdout format. `plan` defaults to JSON. `run` and `replay` default to text. |
| `--report FILE` | For `run`, `plan`, and `replay`, write a [new report file](reporting.md) on Unix. For `ui`, load a report at startup. |
| `--from REPORT` | Required for `replay`. Check the saved plan against the supplied scenario before delivery. |
| `--mode MODE` | Choose the bundled demo backend. The default is `fixed`. Also accepts `buggy`, `race-buggy`, `race-fixed`, `inventory`, `oversell`, `fulfillment` and `stalled`. |
| `--port PORT` | Listen on IPv4 loopback. `demo` defaults to 8080 and `ui` defaults to 0. Port 0 lets the OS choose. |
| `--open` | Ask the system to open the inspector URL in a browser. |

Summaries go to stdout. Usage, setup, and validation diagnostics go to stderr.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Completed delivery with `PASS` or `NOT_EVALUATED`. Also help, version, valid dry-run or plan, and clean demo or inspector shutdown. |
| `1` | Inconclusive verification, runtime or output failure, or invalid scenario or report. |
| `2` | Invalid CLI usage. |
| `3` | Verification `FAIL` from a delivery status or state assertion mismatch. |
| `130` | Delivery or verification canceled, including by Ctrl+C. |

## Offline investigation

```sh
faultline diff base.json candidate.json
faultline summarize base.json candidate.json
faultline summarize base.json candidate.json --format junit
faultline summarize base.json candidate.json --format markdown >> "$GITHUB_STEP_SUMMARY"
```

Use explicit regular files, each at most 2 MiB. No command here contacts the scenario service. Diff emits JSON and returns 0 for a completed comparison, including differences and incompatible plans. Check the change field in automation. Summarize accepts 1–32 paths, keeps argument order and counts repeated inputs separately. Its optional format goes last. JSON is the default. Both commands return 2 for usage, 1 for invalid input or output failure and 130 for handled cancellation during import.

Summary returns 3 for any failed verification, otherwise 1 for incomplete or incompatible evidence or a mix of PASS and NOT_EVALUATED. All PASS or all unevaluated with no incomplete runs returns 0. Counts can overlap. Inspect the verdict when checks are mandatory. Inputs with an unsupported schema or planner appear by one-based index in incompatible. Malformed files stop the command. JSON reports remain authoritative.

JUnit emits one testcase per input. FAIL becomes failure, INCONCLUSIVE or incompatible evidence becomes error, and NOT_EVALUATED becomes skipped unless execution was incomplete, which becomes error. PASS has no error element. A mixed pass/skip suite can therefore exit 1 even if the XML consumer accepts skips. Markdown uses a fixed table, enumerated states and validated IDs inside code spans. Neither export copies filenames or arbitrary build strings. Preserve the command status in CI when collecting summaries.

## Required gates

`faultline gate POLICY.json` executes reviewed private scenarios and returns a structured decision. All non-pass decisions have nonzero exit codes, including 4 for inconclusive required evidence. See the [policy and migration guide](gate.md).

## Policy exports and owned-fixture reduction

```sh
faultline gate-report artifacts/decision.json --format markdown
faultline gate-report artifacts/decision.json --format junit
faultline reduce --fixture compensated
faultline reduce --fixture barrier
faultline reduce --fixture scheduler
```

`gate-report` validates the decision and each embedded report, then returns the decision's existing status. Use `--base` and `--candidate` with the reviewed commit hashes to label exported summaries. Keep the policy and inputs private. An imported decision is historical evidence and cannot satisfy a fresh required gate.

`reduce` is an isolated synthetic reproduction tool. It only accepts the bundled fixtures and uses fresh ephemeral loopback services per trial. Exit 0 means a matching failure was reproduced, 4 means unreproduced, 130 means canceled, 2 means invalid options. This status describes reduction success, not a passing business policy. See the [reduction and team workflow guide](team-ci.md).

`faultline reduce --replay RESULT.json` repeats an owned, validated public reduced membership on fresh local services with the recorded seed and predicate. It refuses unsupported versions, non-public membership and invalid barrier dependencies.
