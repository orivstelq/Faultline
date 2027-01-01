# Required policy gates

`faultline gate POLICY.json` executes the reviewed scenarios directly and emits a version 1 decision to stdout and a human summary to stderr. Supply the private [policy v1](gate-policy-schema-v1.json) and use the [decision v1](gate-decision-schema-v1.json) to validate downstream output. Each embedded report is the existing redacted report v2.

## Migration from run and diff

Existing `run`, `plan`, `replay`, `diff` and `summarize` retain their exit and report formats. A completed incompatible diff can exit zero. A complete unchecked run can also exit zero. Use `gate` for required checks. Existing report v1/v2 files are readable through the investigation commands. Gate only consumes scenarios and runs them afresh; report files cannot supply its evidence.

A trusted policy lists each expected scenario exactly once and specifies:

- A public scenario ID and an approved public contract revision alias.
- The candidate YAML file path and lowercase SHA-256 of the reviewed file bytes. Paths are relative to the policy file unless absolute. Keep the policy and digest private. The decision omits both.
- The expected delivery count and the complete assertion ID, role and operator set. Require configured HTTP statuses and at least one named invariant. If the scenario declares completion assertions, list them too.
- `comparison` as `none`, `advisory` or `required`. For each comparison, specify the separately reviewed baseline scenario path and digest. Baseline definitions must match the candidate after parsing, except for their distinct loopback origins. A different body, assertion operand, schedule or timeout invalidates correspondence.

Check the file bytes and review the assertion path, operand, request and completion semantics before approving a digest and revision. The digest pins actual content inside the private job. It does not establish who approved a policy. In a pull-request workflow, obtain the reviewed policy, scenarios, fixture expectations, and trusted gate binary from a protected source outside the candidate's control. Use fresh isolated services for candidate and baseline. Do not allow a candidate to regenerate the approved digest or substitute a report. The fixture harness dynamically pins only its own synthetic scenarios for its isolated OS-assigned ports.

Fresh live execution makes report substitution impossible at the gate entry point. Public IDs alone never establish equivalence. Duplicate scenarios, duplicate required assertions, and invalid candidate configuration fail preflight before delivery. A changed reviewed file digest leaves scenario identity inconclusive. A missing or unreviewed baseline is recorded as unavailable. Advisory comparison never weakens the absolute candidate policy. Required comparison needs complete compatible observations, even when the baseline itself demonstrates a business failure. An improved candidate with a failing baseline can pass only if its own absolute policy passes. Both failing yields FAIL.

## Stable decision statuses

| Status | Exit | Condition |
| --- | --- | --- |
| PASS | 0 | Every candidate completes its required deliveries, state samples, named invariant and completion checks; any required comparison is compatible and complete. |
| FAIL | 3 | Observed required candidate delivery-status violation or invariant mismatch. |
| INCONCLUSIVE | 4 | Incomplete required observations, uncertain transport, unmet completion, changed reviewed file digest, or missing compatible required baseline. |
| ERROR | 1 | Invalid policy or reviewed candidate contract, known infrastructure or observation error, or failure to write output. |
| CANCELED | 130 | Interrupted execution. |

CLI usage returns 2. A mixed decision prioritizes FAIL, then CANCELED, ERROR, INCONCLUSIVE and PASS. All reasons are retained, including advisory baseline outcomes. A baseline FAIL is a recorded observation and is not a candidate violation. A decision may contain null report fields if a run could not start or a baseline could not be established. The process exit is the required consumer's authority; a failure to emit the decision is nonzero as well.

## Compensated failure

Build the CLI and start `faultline demo --mode balanced --port 8086` in one terminal. In another terminal run the reviewed synthetic [policy](../examples/effects-policy.json).

```sh
./faultline gate examples/effects-policy.json > correct-decision.json
```

Stop the demo and start `faultline demo --mode compensated --port 8086`. Execute the policy again.

```sh
./faultline gate examples/effects-policy.json > compensated-decision.json
```

The first command exits 0. The second exits 3. Every delivery succeeds and all five preexisting inventory checks match. The per-key effect checks A and B fail. The shipped inventory demo and original RC reports remain available.

The standalone [PostgreSQL consumer](../examples/durable-consumer/README.md) reproduces the same failure with committed reservations and jobs. A required CI step can use the command below and collect its decision as an artifact, while preserving its exit code. Run against an isolated environment with the trusted fixture and policy. The local suite tests advisory and required comparison independently.

```sh
uv run --project examples/durable-consumer --locked python examples/durable-consumer/verify.py --binary ./faultline --mode compensated > decision.json
```

Here the intentionally faulty candidate returns 3. Substitute the correct mode to exercise a passing candidate. The single-mode harness returns the gate's actual status. The complete suite treats expected negative outcomes as passing tests.

## CI exports

`faultline gate-report DECISION.json --format markdown|junit|json` validates a saved decision for investigation and returns its recorded gate exit code. Optional `--base COMMIT --candidate COMMIT` label the two actual reviewed revisions. Markdown lists required scenarios, checked assertions, first failed contract and incomplete evidence; JUnit represents every non-pass decision as a failure or error. Export success never replaces a live gate. See the [copyable consumer and provider-neutral workflow](team-ci.md).
