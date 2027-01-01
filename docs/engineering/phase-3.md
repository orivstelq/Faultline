# Phase 3: Independent consumption, scale and release qualification

## Decision

**Local qualification PASS. Release HOLD.** The actual cumulative unpublished candidate is `0.3.0-rc.1`. All deterministic mandatory qualification outcomes matched their frozen expectations. Two independently implemented consumers ran from a clean extracted native archive and both prevented an incorrect required gate from passing. Five cross-target archives reproduced exactly from two allowlisted source snapshots. Only Darwin arm64 was executed natively. The pinned release CI toolchain, remaining native platform tests, external-engineer adoption, signing/notarization, provenance, publication and hosted jobs remain separately gated. No release, PR, commit, push, deployment or account change occurred.

The release decision and separate approval boundaries are in the [launch checklist](../qualification/launch-checklist.md). See the [draft PR description](../qualification/pr-description.md), [candidate release notes](../0.3.0-rc.1.md), [first-consumer, migration and retention guide](../first-consumer.md) and [future independent feedback form](../qualification/adoption-feedback.md).

## Starting point and source identities

Active repository `orivstelq/faultline`, branch `main`, audited and peeled tag v0.2.0 at `f0ccdd8118853dd10cd375397067eab32081496c`. The actual intake tree, including uncommitted Phase 1 and Phase 2 work, was `ac11982c4cbdeb607da7095d4234448c94d416ea`, exactly Phase 2's reconstructed tree. The original RC worktree at `156b203f6530d5adb69813b60e121b841d8a12b5` remained separate. A temporary index captured the intake tree and source patch; the user's Git index was untouched. Phase 2's complete verification ran again at intake. The old reports, original example YAML and stable release assets remained in place.

Host: macOS arm64, Go 1.27.5, Python 3.12.16, uv 0.13.14, native PostgreSQL 18.7, Node 26.15.0 using built-in SQLite. The `.github/go-version` release pin remains 1.26.12. No duplicate Go runtime was installed; therefore the locally reproduced archives are expressly a local candidate on Go 1.27.5, with exact pinned-toolchain qualification outstanding. Actual native archived executable SHA-256 `9fb2138eb4683f1978a1222a63e05b2b0cab49eac115516030ddd0c8139010a7` matches the measured candidate executable. Source-built audited baseline SHA-256 `2137eb6e942048513520f9b3572d0902dbcaaa9846ff822b68647e9b5c598f62` uses identical build flags and toolchain. The final source tree and patch digest are recorded in the reconstruction ledger. Packaging uses an explicit manifest of 140 source/asset inputs whose hashes still match the final working source; handoff documentation and raw evidence are outside that manifest.

The existing single Go module dependency is unchanged. The new Node fixture has zero npm dependencies; its package lock records that fact. The Python fixture dependency lock is preserved. Go BSD-style license/patents and the pinned go.yaml.in/yaml/v3 v3.0.6 mixed MIT/Apache-2.0 LICENSE/NOTICE are copied from locally verified distributions under `licenses/`; the archives include those notices and Faultline's Apache-2.0 license. The generated site includes the compiler's runtime license and YAML notices. The already-cached Playwright 1.66.1 (Apache-2.0) is verification-only. No Node, Python, database runtime or wheels are redistributed in the candidate packages.

## Architecture and changed contracts

- The second consumer, in `examples/lifecycle-consumer/`, is a standalone Node.js HTTP consumer with native SQLite transactions, SQL migration, zero external dependencies, independent expectation/observer modules and frozen expected outcomes. In six causal batches it creates two orders, updates, retries the same event and a distinct event for the same business operation, cancels, retries cancel, and rejects late stale updates. Within each batch distinct tenants are independently scheduled using seeded jitter. Transport identity is tenant/event; business identity is tenant/operation. Receipt, decision, settlement, order, effect and outbox state are read independently from the model's expectations. The faulty double-plus-drop retains six effect and job rows while one business effect is duplicated and another omitted. The same named `missing-effects` and `unexpected-effects` invariant IDs fail in the PostgreSQL and SQLite pipelines. Each case owns a new private database and literal IPv4 loopback server, and the lost-ack case reopens only its previously owned database to retry.
- Optional committed-history evidence is implemented as a versioned observer contract, checked through the existing typed state assertions. SQLite `BEGIN IMMEDIATE` serializes the writer; one per-run counter and the actual committed state observation are inserted atomically with each effect transaction, so rollback removes both. Sequence allocation by itself establishes neither order nor completeness. The observer requires the same per-run scope, terminal delivery count, bounded maximum 128 rows, contiguous unique committed rows, and a terminal watermark equal to covered entries. It reads a consistent transaction. Missing history, gap, contradictory scope or incomplete bounds leaves history violations unavailable and prevents a required history gate from passing. One deliberate transaction transiently commits an over-capacity quantity and a second transaction repairs it. Complete history observes one intermediate invariant violation at watermark 7; final-state-only sampling observes correct final state but historical continuity is explicitly unobserved. Data reports continue to redact raw rows, scope tokens and values. The synthetic supplemental metadata contains only scope-match boolean, bounds, counts and terminal status. This observer-side contract is reusable by an application that independently establishes equivalent commit semantics; it does not infer server-wide order from client timing.
- Add `faultline reduce --replay RESULT.json` for independently confirming an already reduced owned fixture. The bounded importer checks exact public fixture, compatible planner version, predicate, seed, A–F subsequence and intact barrier pairs. Replay starts fresh owned synthetic services and never executes another command, target or report-controlled input. No one-minimality claim is made for replay. Tests cover invalid membership, canceled reduction, deadline and retained worker counts. Existing run, diff and summarize semantics, YAML v1, planner v1, report v1/v2 and gate decision v1 remain intact.
- In packaging, explicit existing and new asset allowlists include executable team runner, both consumer sources, locks, migrations, notices and gate/decision schemas. The original release script still builds each target twice by default, with an optional second clean snapshot and disk cutoff for the local qualification. The five targets remain Darwin AMD64/ARM64, Linux AMD64/ARM64 and Windows AMD64. Public distribution remains Linux and Windows only. Native macOS candidate is linker-ad-hoc signed; it has no Developer ID or notarization. A stable rollback selects the audited source-built v0.2.0 binary in an isolated path. It does not replace anyone's installed executable.
- The static production-relative preview separates unpublished candidate CLI/validator labels from actual published v0.2.0 installation and download links. All three public candidate decisions were freshly captured from the local candidate, and Phase 2's public examples and stable screenshots remain historical records. The browser workbench's additional history example shows a real redacted synthetic decision where final checks and history completeness match but `history-violations` mismatches. The shared Go validator, browser worker and static site never run scenarios or upload private reports.

## Reproduction and clean-room adoption

Complete local qualification from the repository root:

```sh
scripts/phase3_verify.sh
```

The entry point builds an audited baseline and actual candidate with identical release flags, uses the predeclared cost matrix, stages byte-identical source snapshots and packages, inspects memberships and machine formats, installs/reinstalls and exercises the matching native archive from a clean consumer directory, validates both consumers and rollback, checks all historical fixtures, builds and validates the static site, and exercises the three locally available browser engines. To reuse a completed cost run from the exact measured binaries, set `FAULTLINE_PHASE3_COST_EVIDENCE` to its directory. This path is accepted only after verifying the rebuilt binary digests and cost results. The optional `FAULTLINE_PREVIOUS_ARCHIVES` points to a locally verified v0.2.0 archive directory for read-only historical archive inspection. The actual run reused the completed paced cost dataset and inspected the locally retained stable archives.

Both consumer examples are included in the native candidate archive. Extract the reviewed native archive into a new private directory and run the following separately (the fault cases exit 3, corrected cases exit 0):

```sh
node examples/lifecycle-consumer/run.mjs --binary ./faultline --case double-drop
node examples/lifecycle-consumer/run.mjs --binary ./faultline --case correct
FAULTLINE_BINARY=/absolute/path/to/faultline examples/team-ci/run.sh --candidate-mode compensated
FAULTLINE_BINARY=/absolute/path/to/faultline examples/team-ci/run.sh --candidate-mode correct --artifacts corrected
```

The archive does not contain a native database or Node runtime. The Python consumer uses native PostgreSQL and its reviewed uv lock. A developer can start their own scoped services and pass a trusted private `--policy` instead of the synthetic runner modes. These are two self-authored clean-room consumptions of the public binary, not actual adoption or an independent review. The feedback form is provided for a future authorized engineer.

The optional committed-history contract can be demonstrated with `node examples/lifecycle-consumer/run.mjs --binary ./faultline --case transient-history` (FAIL) and `--case transient-sampling` (PASS for final state, history unobserved). Use `--case history-required-absent` to demonstrate that mandatory missing history exits 4. For minimal reproduction:

```sh
./faultline reduce --fixture compensated > reduced.json
./faultline reduce --replay reduced.json
```

Both commands describe reproduction success, not a passing business invariant. A fixed seed reproduces planner inputs, not server interleavings.

## Frozen outcomes and qualification matrix

The predeclared [matrix and measurement plan](../qualification/phase-3-plan.json) and [lifecycle expectations](../../examples/lifecycle-consumer/expectations.json) define the required controls/faults and costs. The final matrix records 52 classified outcomes, including paired lifecycle trials and the team runner's setup/skip paths. It separately records paired PostgreSQL and reduction/replay frequencies.

| Category | Observed |
| --- | ---: |
| Deterministic required faults detected (FAIL) | 24 |
| Known mandatory deterministic false passes / misses | 0 |
| Valid controls passed | 15 |
| False blocks on valid controls | 0 |
| Inconclusive required observations | 9 |
| Infrastructure or setup errors | 2 |
| Canceled required run | 1 |
| Final-state-only sampling, history unobserved | 1 |
| Expected-outcome mismatches | 0 |

The retained 141-vector pure model test still accepts exactly one vector. PostgreSQL tests cover all original Phase 1 controls including wrong amount, substituted identity, missing job, separate tenants, valid rejection, delayed worker, stalled worker, loss of acknowledgement and restart. The Node lifecycle tests add duplicate job, stale update, intermediate over-capacity state and history gaps/conflicts plus unavailable observer. The Node `transient-history` snapshot has 7 committed entries, terminal watermark 7, no gaps/conflicts and 1 violation; all final-state invariants match. The gap case has watermark 6, 5 entries and 1 gap; the conflicting-scope case has 6 entries, 1 gap and 1 conflict. Neither emits a historical violation count or a green history gate.

| Paired recurrence, seeds 7, 42, 99, two repetitions each | Matching outcomes / trials |
| --- | ---: |
| PostgreSQL corrected | 6/6 PASS |
| PostgreSQL compensated | 6/6 FAIL |
| Lifecycle corrected | 6/6 PASS |
| Lifecycle compensated | 6/6 FAIL |
| Lifecycle transient complete history | 6/6 FAIL |
| Reducer compensated | 6/6 reproduced |
| Reducer barrier | 6/6 reproduced |
| Replays of each deterministic reducer | 6/6 each reproduced |
| Scheduler-sensitive reducer | 0/6 reproduced in the paced run (0/18 original repetition trials) |

Other earlier scheduler observations did reproduce intermittently. No deterministic scheduler claim or false one-minimal claim was made. Each successful deterministic reduction retained A,A with the same frozen duplicate predicate and complete delivery observation. The interrupted reduction returned 130 after signaling only its owned process; a deadline-only run returned 4. Contradictory gate status and count substitutions were both refused by `gate-report`. No private scope, event, tenant identifier, target, header, private policy digest or raw row was present in the inspected exported synthetic reports and decisions.

Historical v0.2.0 tracked fixtures (four RC reports and one v1 example), report schemas and stable public demo capture match their audited source bytes. All 25 ordered pairwise diff comparisons and six summary comparisons returned identical structured outputs and exit statuses between the audited binary and candidate. The retained prior public Linux AMD64/ARM64 and Windows AMD64 archives passed the original v0.2.0 archive inspector's checksum, membership and executable-format checks without altering their bytes. No historical report schema changed.

## Product cost and usability

The predeclared plan measures 2, 100 and 1,000 deliveries across every legal width 1 through min(32, count), with three alternating pairs at widths 1, 2, 4, 8, 16 and 32 when legal and one pair at other widths. Delayed completion at maximum width uses three pairs and 60ms fixture delay. Plan, HTTP/client execution, independent observation, gate, gate import, reduction/replay, diff and four-report summary costs are distinct. RSS is maximum resident size of the measured CLI process from Darwin `/usr/bin/time -l`. Go component benchmarks capture three 60ms samples per workload with allocations. Subsequent clean-room tests measure whole local CI recipe wall times. Browser cost uses a separate paired loopback inspector trial and candidate static-worker fixture trial.

The initial rapid run incurred 63 baseline/candidate execution connection failures, 2 gate and 2 decision-import non-pass results and 6 downstream summary non-pass results over 499 measured commands. These were infrastructure observations, not deterministic business misses. The raw failed reports are retained. Isolated 1,000-delivery retries passed after idle, consistent with shared transient socket resource pressure; the exact low-level errno was intentionally redacted. No system network setting was changed. The amended measurement protocol cools down ten seconds after 4,000 planned requests outside each measured operation. Rerunning the unchanged workload yielded 496 measured commands and zero unexpected outcomes. All 206 execution runs passed. The full-width 1,000 delayed wall median flagged the predeclared 25%/2ms threshold (191.0 → 240.8 ms); five additional alternating pairs did not reproduce it (282.9 → 203.6 ms). The original flag and follow-up are retained. Client execution/observation medians were close; extra process wall time varied on both variants. These small noisy observations do not establish a performance improvement or regression. No component allocation threshold (15% and 1 KiB) was exceeded.

Wall medians in ms at maximum legal width, baseline → candidate, three paired samples per condition (candidate-only gate fields):

| Deliveries / width | Plan | Fast run | Delayed run | Delayed observation offset | Gate / gate import |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2 / 2 | 8.91 → 8.22 | 9.57 → 9.63 | 91.62 → 92.41 | 80.00 → 79.87 | 8.98 / 8.44 |
| 100 / 32 | 7.80 → 7.65 | 20.77 → 20.75 | 102.15 → 102.79 | 78.66 → 79.52 | 20.90 / 8.71 |
| 1,000 / 32 | 9.70 → 10.49 | 133.26 → 119.98 | 191.01 → 240.84 | 81.56 → 82.65 | 110.68 / 15.69 |

The 1,000-slot maximum-width fast run used approximately 21.17 → 21.20 MB median CLI RSS and 292,222 → 292,004 B report output. The 1,000-slot gate median was 20.45 MB RSS and 291,973 B decision output. Representative 1,000-slot diff took 13.87 → 13.84 ms and four-report summary 18.46 → 18.81 ms. Local service teardown median was 2.93 ms (outside CLI wall). Six trials per reducer gave medians of 34.9 ms compensated, 35.5 ms barrier and 31.2 ms scheduler, with separate replay timings and raw recurrence. Warm and cold process/fixture costs are descriptive, not guarantees about customer services.

Component medians at 1,000 slots and width 32 (isolated Go allocations, three samples):

| Component | Baseline ns/op → candidate | Bytes/op baseline → candidate | Allocations/op baseline → candidate |
| --- | ---: | ---: | ---: |
| Plan | 4,617 → 4,530 | 33,215 → 33,215 | 4 → 4 |
| Import | 1,921,393 → 1,876,684 | 2,138,503 → 2,008,905 | 94 → 87 |
| Compare | 1,013 → 1,004 | 272 → 272 | 5 → 5 |
| Summarize four overviews | 26.23 → 26.70 | 0 → 0 | 0 → 0 |

The complete 80-row component summary also records 2/100/1,000 slot sizes, representative widths and encode costs. The shared exact report code was retained. The archived native candidate was byte-identical to the inspected cost binary. Each of three benchmark layers is qualified separately; no remote-service or release-wide claim follows.

The comparable loopback inspector path (Chromium, identical saved baseline report bytes, four opens per binary/size) had these warm file-open and renderer/forced-layout medians in ms:

| Deliveries | Warm complete open, baseline → candidate | Renderer layout, baseline → candidate |
| --- | ---: | ---: |
| 2 | 44.08 → 34.43 | 1.25 → 1.25 |
| 100 | 54.37 → 71.84 | 5.45 → 5.15 |
| 1,000 | 51.01 → 56.52 | 5.75 → 5.65 |

These timings include local inspector request and Playwright overhead and browser frame timing; renderer-only cost remained within the small observed range. The 100-slot warm measurement varied in total open time and is not a controlled core-rendering regression. Four isolated opens per browser on the static candidate 1,000-slot planned report measured separately:

| Engine | Cold open ms | Warm open median ms | Renderer median ms | Reset ms / retained workers |
| --- | ---: | ---: | ---: | ---: |
| Chromium 159.0.8154.113 | 127.7 | 45.2 | 5.6 | 18.66 / 0 |
| Firefox 162.0 | 144 | 41 | 7.0 | 61.78 / 0 |
| WebKit 27.2 | 108 | 58 | 9.5 | 24.12 / 0 |

Keyboard, evidence links, light/dark theme switching and contrast, responsive 320/768/1280/1920 px, 200% CSS zoom, public example deep links, history example, malformed/tampered/unsupported imports, anonymous assertions, version 1/2 reports, candidate gate decisions and incompatible comparisons passed on the actual relative base path. Reinspection of already available local reports with the loaded browser worker worked offline; a cold worker still needs its static assets. Repeated import, cancellation and reset left zero retained browser workers. Owned reducer cancellation tests checked worker return and no unexpected persistent goroutine growth. Timing records include cold/warm and reset actual observations, not inferred server ordering.

Clean native archive tests: required Node double-drop 128.5 ms and corrected 127.7 ms; PostgreSQL runner failing 2.69s and corrected 1.92s; entire local team suite 13.40s including fresh setup and error-path tests. These are local artifact adoption recipe timings, not hosted job duration. The archive check and isolated reinstall were from the actual native archive, with identical binary bytes and source-built 0.2.0 rollback.

## Release qualification and materials

The candidate packaging script built twice from two independently copied, allowlisted source snapshots with identical file hashes. It verified every archive member, regular-file mode, architecture signature and all checksums, including licenses, scripts, lockfiles, migrations, reviewed examples and runnable consumer code. All five outputs compared byte-for-byte. The native archive executed on Darwin arm64 and native reinstall produced an identical executable. Its observed macOS signature is linker ad-hoc (no TeamIdentifier); there is no Developer ID signing or notarization.

| Target | Bytes | Local evidence |
| --- | ---: | --- |
| Darwin AMD64 | 3,644,298 | Cross-compiled, format/membership and byte equality verified; native NOT RUN |
| Darwin ARM64 | 3,357,741 | Native archive smoke, both standalone consumers, reinstall and rollback PASS; Developer ID/notarization NOT RUN |
| Linux AMD64 | 3,593,124 | Cross-compiled, format/membership and byte equality verified; native NOT RUN |
| Linux ARM64 | 3,245,083 | Cross-compiled, format/membership and byte equality verified; native NOT RUN |
| Windows AMD64 | 3,679,705 | Cross-compiled PE, member and byte equality verified; native NOT RUN; JSON stdout still necessary for atomic report-writing limitation |

The exact archive checksum record is `packaging/archives/SHA256SUMS` in the final ignored verification directory. Do not treat this local set as a pinned-native release or publish these artifacts. The current public site and archive links are v0.2.0; the candidate public example files are redacted synthetic preview fixtures and version-labeled candidate. `site/dist/` is a checked local static preview (17 pages and 98 linked local destinations) and is unpublished. To inspect it, use the relative-base preview instructions in `site/README.md`.

Release approvals still required: approve the exact Phase 3 source tree, authorized commit/push/PR and the native five-target pinned-toolchain CI, including advisory checks and any costs. Separately authorize tag and stable version selection after native results and source review. Do not alter repository visibility to bypass candidate packaging gating. For the approved stable tag only, authorize `FAULTLINE_PUBLIC_RELEASE_TAG`, `FAULTLINE_PUBLIC_RELEASE_ENABLED`, protected `public-release` environment reviewers, manual public-release dispatch and provenance. Review exact draft checksums and attestations before separately authorizing publication and Pages deployment. No such actions were taken. External adoption remains unverified and should use the clean-room feedback form under authorization. Keep previous releases intact. Rollback was validated by separately selecting the source-built v0.2.0 executable, planning the original example and summarizing the historical report; no global install was replaced.

## Required criteria ledger

| Criterion | Result | Evidence |
| --- | --- | --- |
| Repository identity, ancestry, exact Phase 2 tree, preserved intake/previous evidence | PASS | Intake `source-tree`, `starting-source.patch`, Phase 2 reconstruction, rerun |
| Prior policy, PostgreSQL observer, reduction, CI and browser acceptance | PASS | `phase2-rerun.log` and actual archived candidate matrix |
| Second standalone language/framework, lifecycle, causality, transport vs operation identity | PASS | Node SQLite archive fixture, frozen model, clean-run outcomes |
| Scoped committed-effect sequence, terminal watermark/bounds, gap and contradiction handling | PASS | `history.test.mjs`, Node history sidecars and strict gate decisions |
| Intermediate violation with compensated final state and sampling-only label | PASS | `transient-history`, `transient-sampling`, required absent/gap/conflict cases |
| 141 vectors, double-drop, unexpected key, rejection, stale, duplicate jobs, concurrency, separate tenants, restart, delayed worker | PASS | Clean archive PostgreSQL and lifecycle suites, paired cases, model tests |
| Missing observer, interrupted reduction, contradictory evidence, no known deterministic false passes | PASS | Matrix, public invalid decision and cancellation/deadline records |
| Both consumer pipelines fail same required invariant; seeded repeats and reducer replay | PASS | Qualification frequency and confirmed memberships, bounded public replay tests |
| Original report fixtures, schemas, examples and historical release archives | PASS | Identical bytes, 25 diff comparisons/6 summaries, historical checksums |
| Clean-room adoption script and feedback form | PASS | `phase3_adopt.py`, clean archive and [form](../qualification/adoption-feedback.md) |
| Predeclared 2/100/1,000 throughput and all legal widths, fast/delayed and multi-report | PASS | Paced scale matrix, raw first infrastructure failures retained, follow-up triage |
| Separate timing/allocation/RSS/report sizes, reset and local CI cost, cancellation worker checks | PASS | Scale and component summaries, adoption and browser results; observed zero retained workers |
| Actual production-relative site, keyboard/contrast/zoom/reflow, theme, deep links, file handling, offline and CLI parity | PASS | Static site build/check, Chromium/Firefox/WebKit results |
| First-consumer, migration, decisions, retention, limitations, rollback docs; no hosted history service | PASS | Guides and template |
| Existing release workflows/intent and Windows/macOS limitations | PASS | Workflow review, five-target allowlist, native archive signature record |
| Two identical allowlisted clean source builds, archive checksums, licenses and package membership | PASS | Packaging manifest, repeated byte comparisons and inspected archives |
| Native reinstall/rollback and both consumers from matching archive | PASS | Clean adoption log and exact measured binary digest |
| Draft PR, release notes, local candidate checksum set, site preview, launch checklist and rollback description | PASS | Draft materials and evidence locations |
| Literal-loopback validation/dial, same-origin GET, proxies/redirects disabled, bounds, cancellation/redaction, YAML v1/report v1/v2 | PASS | Existing engine path and tests, CLI smoke, history/replay guards |
| gofmt, `go vet ./...`, native Go normal/race, browser-target vet, CLI/site/fixture and Git diff check | PASS | Final verification log |
| Forward/reverse patch reconstructed from actual Phase 2 starting tree without changing user index | PASS | Intake reconstruction log and source-only patch |
| Other four native platform runs and pinned 1.26.12 build/native qualification | NOT RUN | No compatible local native runtimes for other targets; hosted CI needs authorization |
| Hosted jobs, external independent consumption/adoption, provenance, signing/notarization, publication/deployment | NOT RUN | Release HOLD; explicit approvals/actual evidence required |

## Evidence index and changed-file inventory

Raw local evidence is ignored. Intake `.phase3-evidence/run.CvvgXBqS/` contains `source-tree`, `starting-source.patch`, `start.txt`, `phase2-rerun.log`, initial Node qualification, `benchmark-first/` with anomalies, `benchmark-paced/` with full raw samples, identities and component reports, curated public capture source, historical archive inspection, first failures, source/redaction checks, native signature and reconstruction records. Final verification `.phase3-evidence/verification.Urr5Dhep/` contains `verification.log`, `cost-location.txt`, `cost-triage/`, `browser-cost/`, `packaging/source-manifest.json`, `packaging/archives/SHA256SUMS` and five archive files, `adoption/` with clean consumer logs, isolated install/reinstall/rollback and case artifacts, `matrix/` with the final qualification, compatibility and negative tests, `browser/` with all engine timings and screenshots, and `public-bundle/`. The curated public candidate examples are intentional synthetic source fixtures; no raw private evidence, build output, database, virtual environment or archive is included in the patch.

| Area | Changed files relative to Phase 2 |
| --- | --- |
| Candidate and notices | `internal/buildinfo/VERSION`, `CHANGELOG.md`, `licenses/{README.md,go/LICENSE,go/PATENTS,yaml-v3/LICENSE,yaml-v3/NOTICE}` |
| Node lifecycle | `examples/lifecycle-consumer/{README.md,package.json,package-lock.json,migration.sql,consumer.mjs,observer.mjs,model.mjs,history.mjs,history.test.mjs,expectations.json,run.mjs}` |
| PostgreSQL recurrence | `examples/durable-consumer/{verify.py,paired.py}`, `examples/team-ci/copy_template.py` |
| Confirmed owned replay | `internal/reduce/{replay.go,reduce_test.go}`, `internal/cli/reduce.go` |
| Scale component cost | `internal/report/qualification_bench_test.go` |
| Archive and validation | `scripts/{release.py,inspect_archives.py,smoke.py,phase3_package.py,phase3_adopt.py,phase3_matrix.py,phase3_bench.py,phase3_triage.py,phase3_browser_cost.py,phase3_verify.sh,phase2_browser.py}` |
| Production preview | `site/{build.py,check.py}`, `site/inspector/browser.js`, `site/inspector/examples/{README.md,candidate-correct.json,candidate-compensated.json,candidate-history.json}` |
| Docs and evidence configuration | `.gitignore`, `docs/{cli.md,team-ci.md,standalone-quickstart.md,0.3.0-rc.1.md,first-consumer.md,engineering/phase-3.md,qualification/phase-3-plan.json,qualification/adoption-feedback.md,qualification/launch-checklist.md,qualification/pr-description.md}` |

The reversible phase-specific patch `phase-3.patch` and exact changed-file inventory `changed-files.txt` reside in the intake ledger alongside `reconstruction.log`. They exclude raw evidence and apply to the exact Phase 2 tree. Reverse application restores the Phase 2 tree. The user's index remained unchanged.

## Remaining constraints, disk and spend

No known local deterministic false pass remains. Scope, bounds and terminal history depend on a correct independently trusted observer; the fixture's serialized writer guarantee must not be generalized to arbitrary systems. Local deterministic synthetic scenarios, small stochastic samples, non-native cross-compiled packages and browser timing do not demonstrate actual backend adoption or all platform behaviors. The initial unpaced infrastructure anomalies and follow-up timing flag were retained. The exact pinned native CI, vulnerability/provenance checks, signing/notarization, production-policy integrations and authorized publication remain to be completed before considering a release. Free space was below 80 GB throughout, with about 42 GiB at completion. Packaging checked a 40 GB cutoff before each build, and no unrelated cleanup or Docker operation occurred. Additional spend $0. Everything remains uncommitted on `main`; the user must separately authorize any action that publishes, pushes, launches hosted jobs or changes production state.
