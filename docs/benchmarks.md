# Component measurements for 0.2.0-rc.1

Apple M2, darwin/arm64, Go 1.27.5, default eight logical processors, CGO disabled. The comparison uses a clean archive of tag v0.1.0 with the same two benchmark files as the candidate. Production source under internal matched the tag at the start. Timing includes ordinary machine noise. No external runner was used.

```sh
work=$(mktemp -d)
mkdir "$work/tag"
git archive v0.1.0 | tar -x -C "$work/tag"
sh scripts/paired.sh "$work/tag" "$work/out"
uv run --no-project python scripts/measure.py "$work/out"
```

Use a disposable tag export. The driver copies only the benchmark sources to that export. Ten pairs alternate tag-first and candidate-first. Each Go subbenchmark uses a 150 ms target, adaptive iterations and allocation reporting. Rows below show tag → candidate medians. Time change is the median of within-pair percentage changes. Intervals use a deterministic 10,000-resample paired percentile bootstrap over ten pairs. They describe local variability with few samples and cannot account for systematic host or toolchain effects. Half allocations reflect medians across even sample counts.

The [fixtures](../internal/report/bench_test.go) use 2 or 1,000 planned slots, width two, jitter and one indexed equality check per slot. Plan includes revalidation. Both encoders use the same build label. Import reads compact v1 JSON and Pretty reads indented v1, both with the encoder's key order. Neither exercises network delivery or claims typical end-to-end latency. Nested parses 96 levels of alternating containers. Typed splits and resolves four pointer segments and compares exact decimals. [Raw samples and profile summaries](measurements/) include slower results.

| Workload | Median ns/op | Paired time change, 95% interval | B/op | Allocations/op |
|---|---:|---:|---:|---:|
| 2/Parse | 45,281.0 → 28,756.5 | -35.9% [-38.4, -34.5] | 42,402.0 → 22,698.0 | 502.0 → 275.0 |
| 2/Plan | 856.5 → 711.5 | -17.1% [-18.0, -15.8] | 616.0 → 520.0 | 8.0 → 6.0 |
| 2/Import | 46,487.0 → 9,229.0 | -80.1% [-80.2, -79.9] | 44,307.5 → 6,490.5 | 771.0 → 20.0 |
| 2/Pretty | 49,822.0 → 11,844.0 | -76.3% [-76.4, -76.0] | 45,875.5 → 10,084.5 | 773.0 → 22.0 |
| 2/Encode | 2,636.0 → 2,671.5 | +1.6% [+0.2, +2.2] | 2,177.0 → 2,176.5 | 3.0 → 3.0 |
| 1000/Parse | 3,987,709.0 → 2,155,333.5 | -45.6% [-46.6, -42.9] | 2,474,466.5 → 1,415,489.0 | 39,469.0 → 20,268.0 |
| 1000/Plan | 189,876.0 → 115,234.0 | -39.0% [-39.9, -38.1] | 135,902.0 → 87,877.0 | 1,011.0 → 11.0 |
| 1000/Import | 11,673,157.5 → 2,184,721.0 | -81.3% [-81.7, -81.0] | 12,003,346.5 → 2,585,866.0 | 181,631.5 → 109.5 |
| 1000/Pretty | 12,253,298.0 → 2,781,423.5 | -77.3% [-77.7, -77.0] | 12,364,586.5 → 3,384,103.5 | 181,634.0 → 113.0 |
| 1000/Encode | 583,220.5 → 596,804.5 | +2.3% [+0.1, +3.5] | 325,551.5 → 325,508.5 | 3.0 → 3.0 |
| Nested | 13,481.5 → 13,256.0 | -0.8% [-5.1, +2.8] | 23,010.0 → 23,010.0 | 268.0 → 268.0 |
| Typed | 233.0 → 183.2 | -21.2% [-22.4, -21.1] | 80.0 → 80.0 | 2.0 → 2.0 |

The mixed baseline allocation profile attributed 24% of flat bytes to YAML parser nodes, 18% to JSON tree construction and 17% to deep equality. CPU samples were dominated by runtime activity. The candidate validates YAML tags before decoding the original node, skips token allocation for syntax-only pointer checks and compares typed canonical JSON bytes before falling back to strict tree validation. Unusual field order or escapes may still pay full tree costs plus compaction. Numeric equality and planner randomness are unchanged. Encoding rose slightly. Nested parsing showed no clear improvement. A separate synthetic comparison of two 1,000-row anonymous assertion slices took a median 26,912 ns and 193,408 bytes per operation across five samples. It measures uncertain correspondence only.

## Inspector and process measurements

Use an installed playwright-core on NODE_PATH, CHROME set to an existing Chromium executable and run `node scripts/browser.cjs /absolute/path/to/binary /temporary/directory`. For each binary, four alternating launches each run one cold sample followed by five warm ones. The fixture adapts the repository example into 1,000 sequential synthetic intervals and 1,000 assertions. It is used only for renderer measurements. The timer begins with the same compact JSON string already in memory. It ends at forced layout or after two frame callbacks. Browser file reading, validation, and network costs are excluded. At 1360×760 the candidate draws 50 timeline rows per page and defers hidden views. Warm medians across 20 samples follow.

| Metric | Tag | Candidate |
|---|---:|---:|
| Layout including render work | 76.55 ms | 5.25 ms |
| Through second animation frame | 88.1 ms | 28.9 ms |
| DOM elements | 21,543 | 1,913 |
| Sampled JS heap | 9,167,176 B | 7,854,692 B |
| Stripped native executable | 7,718,626 B | 7,888,946 B |
| Median peak resident memory, seeded plan | 10,190,848 B | 10,518,528 B |

Heap readings fluctuate with collection and exclude native DOM memory. Frame callbacks are refresh-dependent. Executables use the release build flags. RSS comes from five separate macOS `/usr/bin/time -l` runs per binary with `plan examples/seeded-delays.yaml` and stdout discarded. This small workload and the 2.2% binary growth are costs to monitor. The three embedded source assets total 44,126 bytes.
