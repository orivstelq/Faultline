# Faultline 0.2.0-rc.1 engineering report

This historical snapshot records the RC decision at the end of local development. See the [0.2.0 release notes](0.2.0.md) for the stable source.

**Release recommendation · NOT READY for public release.** Local candidate preparation is complete. The macOS arm64 archive passed native checks, and all five internal archives reproduced. The website gate fails because the saved 0.1.0 capture differs from the candidate version. The four other native environments, pinned Go build and hosted gates are outstanding. No public release, website update or hosted workflow was initiated.

The main result is a reproducible way to separate HTTP success from business correctness. In the isolated inventory demonstration both backends accepted all twelve deliveries. Only one kept the expected balance. The same saved reports drive the terminal comparison and the read-only inspector.

## Source and scope

| Reference | Revision or evidence |
|---|---|
| Official [v0.1.0 release](https://github.com/orivstelq/Faultline/releases/tag/v0.1.0) | Annotated tag object `b2b3ea9c4471fe58ba5b0649727d9753f0a67175`, peeled commit `e5cb82fa084c45b3aad253c17c9fb4640927582b` |
| Original local and remote main | `55faf042916be3c2f347a4e85361e60e6b73b05d`, clean single worktree before work |
| Candidate | `candidate/v0.2.0-rc.1` in a separate worktree |
| Measurement and qualification checkpoint | `879a5c1ff51288a94faf71f45af46281594dff2b` |
| Archive source | `9cd12e823284f3c7e5f4904bf74cf17439d95b04` |
| Archive checker correction | `b644c7d7fe2407e15d0b03e56969010db4abb33c`. Subsequent handoff changes cover documentation, captured evidence and the browser test driver. No packaged input changed. |

The [findings register](audit.md) records evidence, impact, proposed remedies, tests and disposition. Main already contained test refinements relative to the tag. The benchmark uses the tagged source itself. Baseline tests passed on both revisions. Race, vet, dependency checks and module consistency passed on the starting main. Two numeric fuzz targets existed before the change. The Go module still has one dependency, go.yaml.in/yaml/v3 v3.0.6. No production service or customer data was involved.

## What changed and what remains stable

- [Scenario contract](architecture.md#extended-invariants-and-completion). Nine operators cover exact scalar equality, same-type inequality, four ordered numeric checks, presence, absence and array cardinality. Ordered numbers use bounded rational arithmetic. Legacy equality retains its original exact decimal algorithm. Path, operator and role identify duplicates. Public labels are opt-in and must be nonsensitive.
- [Observed state](architecture.md#verification). Single observation remains the default. Optional settling requires completion predicates and allows at most eight same-origin GETs within the original deadline. Invariants are sampled on each valid document. A demonstrated extended invariant violation stops the run. Pending completion can end inconclusively. Legacy missing-first precedence, delivery checks and cancellation exits are retained. No automatic delivery retries were introduced.
- [Evidence and compatibility](reporting.md#version-2-and-migration). Unextended inputs emit v1. The strict importer supports [v1](report-schema-v1.json) and [v2](report-schema-v2.json). V2 records public metadata, attempts, valid samples, first and last offsets and terminal outcomes. V1 sample metadata remains unknown. Planner 1, original seeds, batch release semantics and loopback restrictions are unchanged. Six exact tagged plan goldens normalize only the build label.
- [Offline workflows](reporting.md#diff-and-summary-json-version-1). Diff aligns explicit IDs conservatively, identifies schedule conflicts and reports observed changes. Anonymous rows remain uncertain. Summarize reads at most 32 explicitly selected reports and supports JSON, JUnit and Markdown. [CLI documentation](cli.md#offline-investigation) defines failure, skipped, incomplete and incompatible mappings.
- [Read-only inspector](../DESIGN.md). The embedded viewer separates execution, verification and evidence availability. It filters client intervals without changing plan identity, shows relative slot delays and recorded sample endpoints, compares through the same pure Go core, and searches validated JSON without rounding nanoseconds. No execution or server-side file selection routes were added.

## Demonstration results

Each run used a fresh IPv4 loopback fixture and an explicit scenario with only the listener port adjusted. Timing determines the number of samples needed for fulfillment. The [native run and replay log](measurements/native.log) also covers duplicate, race, shuffle and jitter examples. Replay compares schedules and can produce different outcomes on other runs.

| Saved run | Reads / planned | Status mismatches | Samples | State evidence | Verdict and exit |
|---|---:|---:|---:|---|---|
| [Inventory](fixtures/inventory.json) | 12/12 | 0 | 1 | 5 matched | PASS 0 |
| [Oversell](fixtures/oversell.json) | 12/12 | 0 | 1 | 2 matched, 3 mismatched | FAIL 3 |
| [Fulfillment](fixtures/fulfillment.json) | 2/2 | 0 | 4 | 3 matched | PASS 0 |
| [Stalled](fixtures/stalled.json) | 2/2 | 0 | 8 | 2 matched, completion pending | INCONCLUSIVE 1 |

Inventory → oversell was classified as observed degradation with five corresponding IDs. Fulfillment → stalled was changed evidence. Summarizing all four returned FAIL with one failed and one incomplete report. This proves only the recorded behavior of the fictional backends. No continuous correctness, production guarantees, deadlock, server execution order or causal attribution follows.

## Inspector captures

These are actual browser screenshots using the supplied CLI reports. Desktop captures use a 1360-pixel viewport. The [mobile view](screenshots/mobile.png) uses 390×844 viewport emulation.

[Run overview](screenshots/overview.png) · [Dark timeline](screenshots/timeline.png) · [Business invariants](screenshots/invariants.png) · [Comparison](screenshots/comparison.png) · [Evidence explorer](screenshots/explorer.png) · [Mobile](screenshots/mobile.png)

![Observed inventory degradation with the same planned schedule](screenshots/comparison.png)

To reproduce the browser checks, use an existing playwright-core resolvable by Node, set CHROME to a Chromium executable, and run `node scripts/browser.cjs ./faultline docs/fixtures /existing/empty/output-directory`. For installed WebKit set ENGINE to webkit. Omit the output argument for the synthetic large-render benchmark. No browser packages are shipped in the binary.

## Measurements and trade-offs

See the [paired benchmark report](benchmarks.md) for all twelve component rows, variability, intervals, methodology, profiles and reproduction instructions. Ten alternating pairs used the same Apple M2, Go 1.27.5 and fixture code.

| Median workload | Tagged release | Candidate |
|---|---:|---:|
| 1,000-slot compact validated import | 11.673 ms | 2.185 ms |
| Allocated bytes per import | 12,003,346.5 | 2,585,866 |
| Allocations per import | 181,631.5 | 109.5 |
| 1,000-assertion YAML parse | 3.988 ms | 2.155 ms |
| 1,000-slot validated planning | 189.9 µs | 115.2 µs |
| 1,000-slot encoding | 583.2 µs | 596.8 µs |
| Warm Chromium layout, 1,000 rows | 76.55 ms | 5.25 ms |

The large compact import allocated about 78.5% fewer bytes. Its paired time change was −81.3% with a local bootstrap interval of −81.7% to −81.0%. Canonical input benefits most. Reordered and differently escaped inputs still need strict tree validation. Small and large encoding slowed by about 1.6% and 2.3% respectively. The native executable grew by 170,320 bytes. Median peak RSS for a seeded plan grew by 327,680 bytes. Pagination and deferred hidden views account for the layout reduction. These component results do not measure application throughput.

## Qualification matrix

| Gate | Local result |
|---|---|
| Formatting, diff whitespace, vet, module verification and tidy diff | Passed with Go 1.27.5 darwin/arm64. [Qualification log](measurements/qualification.log) |
| Uncached tests and race detector | Passed. Includes planner goldens, bounded scheduling, Unicode, exact numbers, deadline and cancellation cases, legacy precedence, strict report validation, report publication and UI boundary tests |
| New engine, import and CI tests | Passed. Includes virtual time, sample cap, typed validation, mixed status policies, public IDs, comparison, aggregation, XML and Markdown |
| Schema check | Both Draft 2020-12 schemas checked. 22 JSON documents validated, including release goldens, v1 example and synthetic run reports |
| [Bounded fuzzing](measurements/final-fuzz.log) | Six targets passed in a four-second campaign per target with two workers. Scenario 1,247, pointer 42,476, document 271,597, report 2,182, numeric equality 79,281 and equivalent forms 78,750 executions. Short runs provide limited coverage |
| [Dependency advisory scan](measurements/final-advisory.log) | CI-pinned govulncheck v1.10.0 reported no vulnerabilities for the five source target configurations. Results describe this toolchain and database at scan time |
| [Chromium](measurements/chromium.log) and [WebKit](measurements/webkit.log) | Passed local import, invalid-file retention, comparison, keyboard focus, search, sections, large pages, exact 9,007,199,254,740,993 ns display and viewport checks. Chromium also checked clipboard content. Minimum sampled palette contrast 6.00 light and 6.10 dark |
| Firefox and assistive technology | Both installed Firefox builds failed before navigation with a profile-folder error. No screen reader, physical mobile device or formal accessibility certification |
| macOS arm64 | Native build, archive smoke, example runs and replays passed. Extracted executable identical to measured binary. Private reports verified at mode 0600 |
| macOS amd64, Linux amd64, Linux arm64, Windows amd64 | Cross-built and inspected. No native execution. Windows atomic file output remains unavailable |
| Release workflow | YAML parse and shell syntax passed. Public packaging rejected the RC before output. Hosted workflow, native jobs, attestation and reviewer approval pending |
| Documentation website | Local build stopped at the saved-capture version check. Site sources and deployment left unchanged. Static output check blocked |

## Local distribution

The [manifest](measurements/SHA256SUMS) preserves all five SHA-256 digests. Python 3.14.10 and the existing Go installation produced independent identical pairs. The inspector checked exact regular members, modes, asset bytes, architecture and manifest order. All archives include the executable, license, standalone instructions and five examples. VCS stamping is disabled, so retain the archive source revision beside the manifest.

| Target | File | Bytes |
|---|---|---:|
| Internal macOS Intel | faultline_0.2.0-rc.1_darwin_amd64.tar.gz | 3,533,288 |
| Internal macOS Apple silicon | faultline_0.2.0-rc.1_darwin_arm64.tar.gz | 3,251,124 |
| Linux amd64 | faultline_0.2.0-rc.1_linux_amd64.tar.gz | 3,482,564 |
| Linux arm64 | faultline_0.2.0-rc.1_linux_arm64.tar.gz | 3,137,832 |
| Windows amd64 | faultline_0.2.0-rc.1_windows_amd64.zip | 3,549,957 |

Public distribution remains Linux amd64/arm64 and Windows amd64. macOS uses source installation. The internal macOS archives have no Developer ID signing or notarization and must stay private. Windows is unsigned. Respect platform application controls.

## Cost, storage and follow-up

Additional external spend was $0. No paid agents, hosted jobs, deployment, billing changes or commercial API calls. Native development used existing Go, Node, browser engines and uv-managed Python. The workspace grew by about 50 MiB including retained evidence and local Git objects. The temporary isolated Go cache was about 899 MiB before removal. Its fuzz corpus was saved separately. No shared caches or original checkout were removed. dev-storage reported 53.20 GB free initially and 52.67 GB at final measurement. The system-wide change includes activity outside the retained project. Free space remains under the 80 GB warning level and above the 40 GB floor.

Deferred work includes set membership, keyed uniqueness, summation, cross-field conservation, independent fixture version labels, full probe histories and a third reconciliation fixture. Defining numeric budgets and missing-element semantics should precede additional aggregate operators. Keep full histories out of the default report until their redaction and size costs are understood. Investigate Firefox profile setup and complete accessibility checks with real assistive technology.

Follow the [publication checklist](release.md#publication-checklist-for-maintainers). Obtain separate approval for website changes and publication. Resolve the capture mismatch, build with the pinned compiler, verify native CI on the exact reviewed stable source and check the Pages trigger before merging. Only an approved stable tag on canonical main may enter the public workflow. Require native archive smoke checks, attestation, reviewer approval, draft verification and separate publication. Leave the authorization variables off outside that window.

## Portfolio and interview notes

**Portfolio description.** Faultline is a local-first Go workbench for investigating whether bounded event deliveries produce expected business state. It preserves the test schedule, validates redacted evidence and compares outcomes offline.

**Résumé bullets**

- Implemented nine typed state operators and bounded completion sampling in Go while preserving six tagged plan fixtures and the original single-dependency design.
- Reduced median allocated bytes by 78.5% on a 1,000-slot compact report import in ten paired local measurements, retaining strict validation for noncanonical input.
- Built a read-only embedded inspector and shared CLI comparison engine. Reduced median warm Chromium layout from 76.55 ms to 5.25 ms on a synthetic 1,000-row fixture.

**Interview discussion**

1. Explain why all twelve HTTP checks passed while the oversell fixture failed three business invariants.
2. Walk through cancellation, missing evidence, pending completion and why a capped sample window cannot establish liveness.
3. Demonstrate how a byte-identical typed encoding can avoid two generic trees, and why reordered keys still require fallback validation.
4. Show an anonymous v1 assertion comparison and explain why declaration order is insufficient evidence of identity.
5. Separate byte reproducibility, native runtime qualification and authenticated build provenance.
