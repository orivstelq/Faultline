# Phase 1: durable effects and trustworthy CI decisions

## Starting point and scope

The canonical remote is `orivstelq/faultline`. The active checkout is `main`, initially clean, at `f0ccdd8118853dd10cd375397067eab32081496c`, the peeled `v0.2.0` tag and the audited revision. The existing RC worktree at `156b203f6530d5adb69813b60e121b841d8a12b5` remained separate. No commit, push, publication, deployment, hosted job, account change or paid operation occurred.

Execution was local on macOS arm64 with Go 1.27.5, Python 3.12.16, uv 0.13.14, and native PostgreSQL 18.7. The original RC reports are intact under `docs/fixtures/`. Existing examples and the Go module and lockfile are unchanged. The original inventory and fulfillment scenarios, CLI and report representations, proof boundaries, and release workflow were reviewed before changing behavior. The baseline test command was `go test -count=1 ./...` and all packages passed. The baseline binary was built separately before modifying the engine-facing code.

## Architecture decisions

- Preserve the existing YAML v1 parser, execution engine, report v1/v2 schemas and offline investigation commands. The new Go package `internal/gate` runs validated scenarios in-process. It does not import saved reports as required evidence. The private v1 policy pins exact scenario bytes by digest, supplies public revision aliases and enumerates scenario, request and assertion membership. It validates all candidate definitions before executing any. Baselines use independent origins and must match the entire parsed scenario except for the origin. Original redacted observations are embedded in decision JSON.
- Keep the policy in a trusted private job. The reviewed revision names and digests are claims made by the trusted policy owner. Public identifiers alone establish neither content equivalence nor approval. Output omits scenario and policy filenames, target, inputs, operands and digests. The fixed reason list and nested report provide independent verdict and observation detail.
- Add two controlled modes in the in-memory demo. `balanced` applied every event once; `compensated` applied A twice, dropped B, and applied C–F once. Both use the same synthetic event plan and preserve the five original aggregate checks. Add per-key checks using unchanged typed equals assertions.
- Use a standalone Python fixture with PostgreSQL. Tenant/event identity is unique in receipts; tenant/operation identity is unique in decisions. The correct path writes delivery, receipt, operation decision, settlement, reservation, stock change and outbound job within a transaction. The worker marks jobs finished later. The observer uses an independently populated expectation set and a consistent snapshot of committed business rows, without consulting the receipt or decision table. Expected effects, quantities, unexpected effects, settlement, job payload and association, and balance are checked as bounded counts. Rejected operations settle without effects. A lost acknowledgement does not erase committed state.
- The disposable test database is created in a new `initdb` cluster with a private socket, no database TCP listener, and a distinct case schema for each test. No external database URL or reset pathway exists. Python dependencies are isolated from the Go module. Psycopg and its binary wheel are pinned to 3.2.13 (LGPL-3.0-only) for transactional database access and parameterization; typing-extensions is locked at 4.16.0 (PSF-2.0), with Windows-only tzdata licensed Apache-2.0. The dependency metadata and installed distributions were inspected. No Python wheel is bundled in Faultline's release archives.

## Reproduction

Run all verification from the repository root using the installed runtimes:

```sh
scripts/phase1_verify.sh
```

The script creates a new ignored evidence directory, runs formatting, vet, normal and race Go tests, CLI smoke and demo experiments, the pure model tests, the PostgreSQL tests with a copied binary and fixture in a clean consumer directory, both required single-mode cases and site build/checks. No external service or container is required. The synthetic inputs are generated locally using OS-assigned loopback ports. The script preserves every gate decision and original CLI report in its evidence directory. To use the static reviewed synthetic policy at port 8086, start a fresh `balanced` or `compensated` demo and use:

```sh
go build -o ./faultline ./cmd/faultline
./faultline gate examples/effects-policy.json > decision.json
```

For the standalone PostgreSQL fixture, the correct and compensated commands respectively return 0 and 3. Execute each separately.

```sh
uv run --project examples/durable-consumer --locked python examples/durable-consumer/verify.py --binary ./faultline --mode correct
uv run --project examples/durable-consumer --locked python examples/durable-consumer/verify.py --binary ./faultline --mode compensated
```

The full fixture suite uses `verify.py --binary ./faultline` without `--mode`. It asserts expected negative exit codes rather than converting a single candidate's failed decision into a success. `test_model.py` enumerates all 141 count vectors in `{0,1,2}^6` with sum six. The only accepted vector is six ones. It also tests substitution, tenant collision and incorrect quantity with a correct row count.

## Test matrix and measured results

| Case | Deliveries and observations | Expected and observed result |
| --- | --- | --- |
| Released inventory | 12/12 successful, 5 aggregate matches | PASS / exit 0 |
| Released oversell | Same plan, 12/12 successful, three aggregate mismatches | FAIL / exit 3 |
| Released fulfillment | 2/2, completed | PASS / exit 0 |
| Released stalled | 2/2; completion unresolved | INCONCLUSIVE / exit 1 (legacy run) |
| Balanced and compensated demo, old aggregate checks | Each 12/12 successful, five checks matched | Both PASS / exit 0 |
| Balanced strict policy | 12/12 successful, 12 assertions matched | PASS / exit 0 |
| Compensated strict policy | 12/12 successful, 10 matches, A/B mismatches | FAIL / exit 3 |
| PostgreSQL correct | 12/12 successful, 8 matches, 4 samples, peak client in flight 6 | PASS / exit 0 |
| PostgreSQL compensated | Same aggregate reservations and balance; missing B and duplicate A | FAIL / exit 3 |
| PostgreSQL substitute, wrong amount, missing job | 12/12 successful; independently detected effects or jobs | FAIL / exit 3 each |
| PostgreSQL stalled worker | 12/12 successful, completion pending | INCONCLUSIVE / exit 4 |
| Tenant isolation, distinct events for one operation, valid rejection | Eight successful deliveries | PASS / exit 0 |
| Faulty global event identity | Same event alias across two tenants, one expected effect missing | FAIL / exit 3 |
| Lost acknowledgement | Unknown HTTP outcome after commit; independent observer confirms one reservation | INCONCLUSIVE / exit 4 |
| Retry after consumer restart | One new transport delivery, previously committed operation remains singular, jobs settle | PASS / exit 0 |
| Advisory missing baseline | Candidate correct, advisory baseline unavailable | PASS / exit 0 |
| Required missing or incompatible baseline | Candidate correct but comparison unavailable | INCONCLUSIVE / exit 4 |
| Required failing baseline, passing candidate | Compatible fresh runs; observed improvement | PASS / exit 0 |
| Required both fail; advisory failing candidate | Absolute candidate business failure retained | FAIL / exit 3 |
| Required baseline unavailable, candidate fails | Business failure and other uncertainty retained | FAIL / exit 3 |
| Policy tampering and invalid membership | Wrong count, role, operator, missing/duplicate assertions or runs; stale report substituted | ERROR or INCONCLUSIVE / nonzero, no delivery |
| Known infrastructure failure, cancellation | Closed origin; canceled context | ERROR / exit 1; CANCELED / exit 130 |

The aggregate blind spot is synthetic. It is not a claim about the correct inventory demo or an external service. The independent observer exposes no raw business rows or payloads. The baseline tests and first fixture failure are recorded locally. The first database run encountered a TCP reset with a six-request batch and the default Python listen backlog; increasing the fixture backlog to 64 resolved it in subsequent runs. The first policy test after identity classification changed also caught an incorrect expected status for a nonexistent stale-report path; the assertion was corrected, with an additional actual report substitution test retained.

## Contract changes

The public `gate` command uses a separate policy and decision version. See [gate migration guide](../gate.md), [policy schema](../gate-policy-schema-v1.json) and [decision schema](../gate-decision-schema-v1.json). PASS is zero, FAIL is 3, INCONCLUSIVE is 4, ERROR is 1 and CANCELED is 130. Invalid CLI arguments are 2. Mixed reasons prioritize FAIL, CANCELED, ERROR, INCONCLUSIVE, then PASS. A witnessed mismatch takes precedence over missing completion, and the missing completion remains visible. A failing baseline does not excuse a failing candidate. Mandatory comparison requires compatible, complete observations. Legacy reports remain investigation artifacts with no invented evidence. `run`, `diff` and `summarize` retain their existing semantics.

## Criteria and verification ledger

| Criterion | Result | Evidence |
| --- | --- | --- |
| Correct repository/ancestry, clean tracked and untracked starting state | PASS | Baseline source identity and `start.txt`; original RC worktree retained |
| Existing tests and released reports/examples | PASS | `baseline-test.log`, `rc/`, original tracked fixture diff empty |
| Existing blind spot and compensated model | PASS | `demo/`, 141-vector pure model test |
| Durable independent consumer, transaction and outbox | PASS | `postgres/`, local cluster and separate expectation model |
| Tenant collision, unexpected key, incorrect quantity | PASS | Pure tests and PostgreSQL fault cases |
| Concurrency, delayed worker, rejection and restart | PASS | PostgreSQL gate decisions; peak client concurrency and sampling recorded |
| Absolute gate, required and advisory comparison | PASS | `internal/gate/gate_test.go`, separate required correct/compensated decisions |
| Strict membership, reviewed definitions, stale substitution and incomplete evidence | PASS | Gate tests, private digest check, stalled/lost-ack decisions |
| Versioned schema, human summary, migration guidance and policy fixture | PASS | Gate command, schemas and docs; `schema-validation.log` (14 decisions plus policy) |
| Loopback validation/dial, same-origin GETs, disabled proxies/redirects, cancellation and bounds | PASS | Unchanged execution path; existing scenario and execute tests plus CLI smoke |
| Redacted reports, legacy v1/v2 compatibility | PASS | Existing report, CLI, UI tests and gate tests; fixtures unchanged |
| Formatting, vet, normal Go tests, race Go tests, CLI and site | PASS | Final `verification.log` |
| Clean consumer directory and built CLI | PASS | Final `consumer/` harness and single-mode consumer decisions |
| Reversible patch and source reconstruction | PASS | `phase-1.patch`, manifest and reconstruction log |
| Hosted CI, real adoption, independent review, published release | NOT RUN | Local simulation only; these activities are outside this phase's authorization |

## Evidence and changed-file inventory

The ignored local `.phase1-evidence/20270101/` directory holds `start.txt`, `baseline-test.log`, `rc/`, the baseline binary and four baseline reports, `first-failures.txt`, the initial successful database retry, later database results and `schema-validation.log`. The final run is in `.phase1-evidence/verification.8Ws6lccU/` with `verification.log`, `demo/`, `postgres/`, `required-correct.json`, and `required-compensated.json`. The local `.phase1-evidence/20270101/phase-1.patch` excludes evidence, generated binaries, virtual environments, site output and unrelated files. The patch is generated using a temporary index, then applied to an archive of the starting commit and checked against the intended working-tree contents. Reverse application is verified against the same baseline. The user's index is unchanged. The tree identities, patch digest and changed paths are in `reconstruction.log` and `changed-files.txt` alongside the patch.

| Files | Change |
| --- | --- |
| `.gitignore` | Ignore phase evidence and the fixture's local Python environment/cache |
| `internal/cli/{cli,demo,report,gate}.go` | Gate command, help and new synthetic demo modes |
| `internal/gate/{gate,gate_test}.go` | Private policy validation, fresh execution, decision, comparison and tests |
| `internal/demo/demo.go` | Balanced and compensated effects |
| `examples/effects.yaml`, `examples/effects-policy.json` | Reviewed synthetic per-key contract and policy |
| `examples/durable-consumer/{README.md,consumer.py,model.py,migration.sql,pyproject.toml,uv.lock,test_model.py,verify.py}` | Independent Python/PostgreSQL fixture, lock, migrations and executable tests |
| `scripts/{phase1_demo.py,phase1_verify.sh}` | Local verification and evidence capture |
| `docs/{cli.md,reporting.md,gate.md,gate-policy-schema-v1.json,gate-decision-schema-v1.json,engineering/phase-1.md}` | CLI contract, migration, schemas and handoff |

## Limitations and next phase

Results apply to synthetic local services and the current Darwin arm64 host. Native Linux and Windows compatibility and hosted PR enforcement remain unverified. The fixture worker is an intentionally controlled local process; it does not prove exactly-once delivery to an external system, server commit order or complete observation history. The observer's expectation source must be trusted separately from candidate code. Gate's private policy is not a signed attestation and does not authenticate a service beyond existing literal-loopback controls; run against fresh isolated origins. The original stable release version remains in place. The next phase needs the trusted source and policy distribution model, platform qualifications, and any further scope separately authorized.

Disk was below the requested 80 GB warning threshold throughout, approximately 44 GiB available. No heavy compatibility jobs, cleanup of unrelated files, or incremental spend were undertaken. Additional spend was $0. The work remains uncommitted in the active checkout on `main`.
