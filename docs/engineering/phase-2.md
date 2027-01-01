# Phase 2: Team CI, smaller reproductions and browser reports

## Starting point

The active repository is `orivstelq/faultline`, `main` at audited and peeled v0.2.0 commit `f0ccdd8118853dd10cd375397067eab32081496c`. Phase 2 begins from the actual uncommitted Phase 1 source tree `6073a3c10913294d52d7800c0932bba4404c0ac5`. The temporary-index snapshot matches Phase 1's recorded reconstructed tree byte for byte. The RC worktree remains at `156b203f6530d5adb69813b60e121b841d8a12b5`. Phase 1's tracked and untracked changes, reports and raw evidence were preserved. Before Phase 2 behavior changes, the entire `scripts/phase1_verify.sh` suite passed again. See `phase1-rerun.log` in the phase intake evidence.

The work is local and uncommitted. Go 1.27.5 on Darwin arm64, Python 3.12.16, uv 0.13.14 and PostgreSQL 18.7 were used. The initial free space was 46.48 GB (43.29 GiB), below the requested warning threshold. No Docker, hosted CI, publication or deployment was performed. No new Go runtime dependency was added. The static validator uses the existing Go standard library and report logic. The Go WebAssembly runtime shim is copied with its BSD-3-Clause license. Browser tests use the pinned, already cached Playwright 1.66.1 (Apache-2.0) as a verification-only tool with installed browser executables. The separately locked Phase 1 database dependencies are unchanged. The inert CI example includes a pinned uv installation step and must be approved before it is enabled.

## Architecture and contracts

### Consumer workflow

`examples/team-ci/copy_template.py` exports a standalone consumer directory, including the fixture lock, native PostgreSQL migration and runner. `run.sh` accepts either an explicitly supplied local candidate binary or a reviewed version/archive/digest pin. The archive bootstrap hashes the bounded archive before extracting only the required regular executable, checks its version and verifies Phase 2 command presence. The sample pin contains placeholders; no unpublished release is claimed available.

The synthetic runner provisions a fresh cluster and separate base/candidate schemas by default, or accepts an explicitly selected runner-owned mapped PostgreSQL service on literal loopback and creates a new uniquely named database. It starts two independently isolated consumer instances on assigned IPv4 loopback ports, waits for health with deadlines, and runs the private gate policy with separate baseline and candidate origins. A real consumer can use the same runner with its own reviewed private policy and isolated origin lifecycle. The workflow example is inert outside `.github/workflows`; it requires explicit enablement if copied there, read-only repository permissions, pinned actions, bounded timing and three-day redacted artifact retention. It is prepared locally only. A production adoption must pin the approved PostgreSQL image digest and distribute the trusted runner, pin, expectation model and policy independently of candidate-controlled files.

`faultline gate-report` uses a bounded strict decision importer that verifies nested reports with `report.Read`, checks public membership and recalculates the expected decision reasons and status from observations. The importer cannot establish authentic policy approval or freshness; `gate` still executes the private approved definition directly. Markdown and JUnit exports show public scenario/revision, checked assertions, first observed violation, remaining evidence and actual commit labels when supplied. Non-pass decisions retain their exit code in every export. The runner records separate setup/skipped status when no policy decision could be produced. A successful report export cannot mask the gate status. Existing offline report and summary formats remain unchanged.

### Reduction

`faultline reduce` accepts only three bundled synthetic modes, never arbitrary URLs, commands, YAML, or report-controlled actions. Every trial creates a fresh loopback server and regenerates expected effects from retained membership. The predicate requires the `no-double-A` bound to fail (more than one effect for bin-A), successful HTTP completion, and a matched `settled` assertion. This retains the duplicate application even when other aggregate observations change after reduction. Independent groups are tried before slot deletions; shift to a no-jitter plan if the original predicate remains. The controlled barrier groups cannot lose just one member because synchronization would no longer be valid. The scheduler-sensitive variant removes the barrier and uses a scheduling hint. Each result records planner version, seed, original and reduced membership, confirmed reports, all trials, total conservative planned request count and repetition denominators. Limits are 64 trials, 512 requests, 60 seconds, concurrency two, and twelve original deliveries. One-minimality is explicit only for conclusive search of admissible single deletions on deterministic fixtures. A best confirmed result is retained on exhaustion.

### Browser investigation

The static site generator compiles `cmd/faultline-browser` to WebAssembly with the actual Go report importer, gate decision importer, and comparator. It exposes only validation and comparison, not an execution or file-system interface. The static worker handles local byte buffers and returns canonical validated JSON. Cancellation terminates the worker; reset clears the in-memory report, comparison, decision and rendered data. The existing local workbench still uses its loopback-only validation endpoints and shared renderer. The browser adapter fetches validator assets and allowlisted public synthetic examples, never private report contents. No persistent browser storage, automatic upload or analytics were added.

The workbench supports report v1/v2, decision v1, direct pairs and selectable embedded reports. It shows equal successful delivery counts and the public A/B effect outcomes, accessible evidence links, validated JSON preview and the original client timeline qualifications. The 2 MiB report bound is unchanged; decisions have a 32 MiB import cap. A strict same-origin content policy allows WebAssembly and its worker without general JavaScript eval. The production site runs at the same relative base path as the existing site. The public example URL is `inspector/index.html#public-example`. Only two curated synthetic redacted decisions are checked into the site fixture directory, distinct from raw evidence.

## Reproduce locally

```sh
scripts/phase2_verify.sh
```

This is the full local verification entry point. It runs formatting, vet (including the browser-target command), normal and race Go tests, CLI smoke, fresh public bundle, reduction tests, Phase 1 PostgreSQL/pure model checks, clean copied standalone consumer and mapped native service checks, pinned archive acceptance and checksum tamper rejection, website build/check and browser parity. It records a unique ignored evidence directory. The earlier Phase 1 verification is retained separately.

Build and reproduce the failing-to-corrected consumer walkthrough:

```sh
go build -o ./faultline ./cmd/faultline
python3 examples/team-ci/copy_template.py /new/consumer-directory
cd /new/consumer-directory
FAULTLINE_BINARY=/absolute/path/to/faultline ./run.sh --candidate-mode compensated
FAULTLINE_BINARY=/absolute/path/to/faultline ./run.sh --candidate-mode correct --artifacts corrected
```

The first exits 3; the corrected run exits 0. Run the commands separately. Review `artifacts/summary.md`, `artifacts/junit.xml`, and `artifacts/decision.json`. In a real PR, supply the actual commit pair and a trusted reviewed contract; this walkthrough uses synthetic modes and no actual PR. The artifacts can be opened locally in the static inspector. For a private application already isolated by your CI runner, pass `--policy /private/policy.json` to the same runner.

```sh
./faultline reduce --fixture compensated
./faultline reduce --fixture barrier
./faultline reduce --fixture scheduler
python3 scripts/phase2_bundle.py ./faultline /new/public-bundle
```

The site build instructions remain in `site/README.md` and now use the pinned Go compiler for the browser payload. The browser parity harness serves the site at `/faultline/inspector/`, loads local fixtures rather than uploading them, and measures file-open to a rendered frame separately from synchronous rendering.

## Verification and measured results

| Team workflow test | Result |
| --- | --- |
| Fresh compensated candidate, correct baseline | FAIL / 3; first failed `missing-effects`; baseline comparison uncertainty retained |
| Correct candidate, correct baseline | PASS / 0 |
| Required baseline absent; advisory baseline absent | INCONCLUSIVE / 4; PASS / 0 |
| Incompatible reviewed baseline operands | INCONCLUSIVE / 4 |
| Required suite skipped | INCONCLUSIVE / 4 with separate runner status |
| Simulated failed setup | ERROR / 1 with separate runner status |
| Canceled gate | CANCELED / 130 with retained decision |
| Export wrapper returns zero after failed gate | Required runner still returns 3 |
| Mapped service backed by newly initialized native PostgreSQL | PASS / 0, unique database and namespaces |
| Reviewed archive-shaped test fixture and modified pin | Successful verified extraction, tampered digest refused without creating executable |

The archive verification test wraps the native local candidate in a synthetic archive with the expected filename shape solely to test integrity, member and version checks. No Linux release archive was executed or qualified. No hosted runner service container was launched. The copied template executed the compiled candidate outside the source layout and preserved failures and corrected artifacts.

| Reduction fixture | Original → best | Frequency | Trials / requests | Minimality |
| --- | --- | --- | --- | --- |
| Compensated | 12 → A,A, no jitter | Original 1/1, final 1/1 | 9 / 46 | One-minimal; both admissible single deletions passed |
| Barrier | 12 → A,A, no jitter | Original 1/1, final 1/1 | 7 / 44 | One-minimal under intact-pair dependency; no admissible individual deletion |
| Scheduler-sensitive | 12 → 11, no jitter | Original 1/3, final 1/2 | 32 / 340 | Budget exhausted, best confirmed retained; no minimality claim |

An earlier scheduler run reproduced 0/3 original schedules and returned explicit unreproduced (4). This variation is evidence that a matching seed is insufficient to determine the server's commit order. No statistical confidence interval is implied by the small sample counts.

Browser parity exercises v1 anonymous evidence, v2 inventory, incomplete/stalled completion, incompatible paired plans, malformed and unsupported versions, canonical v1 gate decisions and tampered decisions, and a 1,000-delivery planned report. Chromium, Firefox and WebKit were exercised with the installed executables. Widths 320, 768, 1280 and 1920, 200% CSS zoom, keyboard tabs and assertion evidence links, light/dark status contrast, cancellation, reset and full production-relative URLs were checked. Network instrumentation permits only GETs to the static inspector origin. The production site contains no private report data.

| Browser | Cold open (ms) | Warm open median (ms) | Renderer median (ms) |
| --- | ---: | ---: | ---: |
| Chromium 159.0.8154.113 | 125.4 | 41.7 | 5.45 |
| Firefox 162.0 | 174 | 48 | 7.0 |
| Webkit 27.2 | 111 | 48 | 9.5 |

The final browser results are recorded in `browser/results.json`. Timing distinguishes file-open through the rendered frame from synchronous report DOM rendering. These are four local planned-report observations per installed browser (one cold open after reset, three warm opens); they are descriptive and not a platform benchmark.

## Required criteria and evidence

| Criterion | Result | Evidence |
| --- | --- | --- |
| Repository identity, audited ancestry, exact uncommitted Phase 1 baseline, prior verification | PASS | Intake `source-tree`, `starting-source.patch`, Phase 1 reconstruction and rerun log |
| Released examples, compensated duplicate, PostgreSQL independent expectation observer and exact gate verdicts | PASS | `phase1-postgres/`, `public-bundle/`, original Phase 1 tests |
| Copyable consumer template, pinned verification path and unpublished local override | PASS | `consumer/`, archive acceptance/tamper cases, `examples/team-ci/` |
| Unique disposable state and bounded readiness, base/candidate and mapped loopback | PASS | `team-cases/mapped-service/`, native owner cluster and clean-copy runner |
| Prepared GitHub Actions example and neutral shell recipe | PASS | Inert `faultline.yml.example` and template README; no active external execution |
| Actual hosted PR enforcement on a customer's application | NOT RUN | Outside local authorization; real revision builds, trusted policy distribution and hosted service selection remain prerequisites |
| Markdown/JUnit decision exports, first failure, missing evidence, commit pair, replay and retention | PASS | `team-cases/failing/summary.md`, JUnit, reports and importer tests |
| Missing baseline, skipped suite, mismatched contracts, cancellation, failed setup and export status preservation | PASS | `team-cases/` and CLI/export tests |
| Frozen reducer predicate, causal dependencies, regenerated expectations, bounded trials and explicit exhaustion | PASS | `reduce-*.json`, `internal/reduce/reduce_test.go` |
| Deterministic barrier separate from scheduler sensitivity, frequency and minimality | PASS | Measured reduction matrix, earlier unreproduced scheduler evidence |
| Install-free static validation and comparison using Go logic, read-only import and supported versions | PASS | `cmd/faultline-browser`, worker, strict import tests and static browser parity |
| Equal HTTP totals, per-key failures, evidence navigation, public-only URL, progress/cancel/reset and export preview | PASS | Static public bundle and local browser tests |
| Local reports in memory, no automatic uploads/storage/analytics | PASS | Static browser test verifies only same-origin GETs, worker and reset implementation |
| Chromium, Firefox, WebKit parity, 320–1920 widths, CSS zoom, keyboard, light/dark | PASS | Browser results and screenshots |
| Full file-open and renderer timing, production relative site build | PASS | Browser metrics, generated site/check results |
| Literal loopback validation/dial, same-origin state GETs, disabled proxies/redirects, cancellation, bounds and redaction | PASS | Existing engine path untouched, original Go tests, CLI smoke and fixture cases |
| YAML v1/report v1/v2 compatibility | PASS | Report/scenario/CLI/browser parity tests and released examples |
| gofmt, vet, normal/race tests, CLI, site, fixture and diff check | PASS | Final verification log |
| Standalone binary in clean consumer directory | PASS | Copied runner and artifacts |
| Forward/reverse patch reconstruction from exact Phase 1 tree, user index untouched | PASS | Reconstruction log and changed-file inventory |
| Hosted jobs, native Linux/Windows, publication, independent external review or release | NOT RUN | Separate authorization/qualification required |

## Evidence and changed files

The intake `.phase2-evidence/run.2VuSZy3f/` contains the original Phase 1 tree snapshot (`source-tree`, `starting-source.patch`), tool/source record, `phase1-rerun.log`, first failures and browser retries, reduction trials and team workflow exploratory results. The final verification is `.phase2-evidence/verification.F8j6Tjgd/`, containing `verification.log`, `public-bundle/`, `reduce-*.json`, `phase1-postgres/`, `consumer/`, `team-cases/` and `browser/`. The source-only `phase-2.patch`, `changed-files.txt` and `reconstruction.log` reside with the intake ledger. The patch is relative to the exact Phase 1 source tree, not only the audited commit. All raw evidence, generated binaries, site output and Python environments are ignored. The two allowlisted public examples are intentionally redacted synthetic source fixtures.

| Area | Changed files relative to Phase 1 |
| --- | --- |
| Gate decision and CLI | `internal/gate/import.go`, `import_test.go`; `internal/cli/gate_report.go`, `gate_report_test.go`, `cli.go`, `report.go`, `export.go` |
| Reducer | `internal/reduce/reduce.go`, `reduce_test.go`; `internal/cli/reduce.go` |
| Browser/workbench and site | `cmd/faultline-browser/main.go`; `internal/ui/assets/{index.html,app.js,style.css}`; `site/inspector/{browser.js,worker.js,examples/*}`; `site/build.py`, `site/README.md` |
| Consumer | `examples/team-ci/{README.md,bootstrap.py,copy_template.py,faultline.yml.example,pin.example.json,run.sh}`; `examples/durable-consumer/{consumer.py,team.py,test_team.py}` |
| Verification and docs | `scripts/{phase2_browser.py,phase2_bundle.py,phase2_verify.sh}`, `docs/{cli.md,reporting.md,gate.md,team-ci.md,engineering/phase-2.md}`, `.gitignore` |
| Prepared site build workflows | `.github/workflows/{ci,pages}.yml` use the existing pinned Go action to compile the validator. No workflow was dispatched. |

## Known limitations and next phase

The local verification uses synthetic data and native macOS arm64 services. The archive path and runner-host configuration are prepared for Linux but hosted behavior is not yet qualified. The supplied workflow example must be separately authorized and wired to a protected policy and approved runtime/image pins. The fixture simulates two implementations, rather than checking actual externally supplied base and candidate revisions. The decision importer authenticates structure and consistency, not provenance; a saved decision cannot replace live `gate`. The reducer is deliberately limited to owned synthetic fixtures; it does not promise globally minimal sequences or deterministic server scheduling. Browser measurements cover a planned 1,000-slot report, not a user service under load. Native browser chrome zoom was not separately tested; 200% CSS zoom and responsive viewport checks passed. The static deployment and adoption remain unverified.

Free space remained around 43 GiB, below the requested 80 GB warning threshold. No unrelated cleanup or resource-intensive hosted build was performed. Additional spend $0. No commit, push, hosted job, PR, release, deployment or publication occurred. Phase 3 should begin from the verified Phase 2 tree once provided, and account for these qualifications.
