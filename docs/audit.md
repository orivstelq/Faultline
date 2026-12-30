# Baseline findings

Reviewed v0.1.0 (e5cb82f) and main (55faf04). The intervening changes under internal are tests only. The table records product and engineering impact.

| Finding and evidence | Impact | Correction and regression check | Disposition |
|---|---|---|---|
| scenario.Parse decodes the same bytes twice to enforce KnownFields | Medium allocation cost | Measure node reuse against nested unknown keys, scalars and document bounds | Profiled |
| report.decode builds two generic trees, a typed report and a deep comparison | High allocation cost at 1,000 slots | Measure exact canonical byte comparison with strict fallback and malformed inputs | Profiled |
| Pointer tokens split during validation and verification | Small per lookup | Benchmark repeated typed evaluation before caching | Measured separately |
| execute.verify reads once and represents missing separately from null | High for delayed completion | Explicit settling with cancellation and count tests, retain legacy precedence | Planned |
| scenario.Validate rejects repeated paths and assertion.go accepts only equality | Medium expressiveness | Bound new typed operators and allow independent checks, test invalid operands | Planned |
| report.Assertion IDs encode positions only | High risk of false correspondence | Opt-in public IDs and uncertain unmatched rows, golden v1 imports | Planned |
| ui.renderDeliveries and renderPlan build every row at load | Medium for large evidence | Browser measurements and bounded rendering | Planned |
| Public workflow fixes both tag and asset list to v0.1.0 | High for next release | Require explicitly authorized stable tag, verify VERSION and derive filenames | Planned |
| No offline aggregate or CI export in cli.RunContext | Medium integration gap | Bounded, validated inputs and adapter tests | Planned |
| dispatch, exchange, JSON Unicode walk and report.Prepare enforce existing boundaries | Critical constraints | Preserve batch join, literal dial, byte limits, strict duplicates, scalar precision and no-replace publication | Retain tests |
