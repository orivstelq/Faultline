# Baseline findings

Reviewed v0.1.0 (e5cb82f) and main (55faf04). The intervening changes under internal are tests only. The table records product and engineering impact.

| Finding and evidence | Impact | Correction and regression check | Disposition |
|---|---|---|---|
| scenario.Parse decodes the same bytes twice to enforce KnownFields | Medium allocation cost | Measure node reuse against nested unknown keys, scalars and document bounds | Optimized, measured and tested |
| report.decode builds two generic trees, a typed report and a deep comparison | High allocation cost at 1,000 slots | Measure exact canonical byte comparison with strict fallback and malformed inputs | Optimized, measured and tested |
| Pointer tokens split during validation and verification | Small per lookup | Benchmark repeated typed evaluation before caching | Syntax check avoids token allocation. Evaluation still splits once per sample |
| execute.verify reads once and represents missing separately from null | High for delayed completion | Explicit settling with cancellation and count tests, retain legacy precedence | Implemented and locally tested |
| scenario.Validate rejects repeated paths and assertion.go accepts only equality | Medium expressiveness | Bound new typed operators and allow independent checks, test invalid operands | Implemented and locally tested |
| report.Assertion IDs encode positions only | High risk of false correspondence | Opt-in public IDs and uncertain unmatched rows, golden v1 imports | Implemented and locally tested |
| ui.renderDeliveries and renderPlan build every row at load | Medium for large evidence | Browser measurements and bounded rendering | Implemented and locally tested |
| Public workflow fixes both tag and asset list to v0.1.0 | High for next release | Require explicitly authorized stable tag, verify VERSION and derive filenames | Implemented and locally tested |
| No offline aggregate or CI export in cli.RunContext | Medium integration gap | Bounded, validated inputs and adapter tests | Implemented and locally tested |
| dispatch, exchange, JSON Unicode walk and report.Prepare enforce existing boundaries | Critical constraints | Preserve batch join, literal dial, byte limits, strict duplicates, scalar precision and no-replace publication | Preserved. Native Windows qualification pending |
| The v1 status-mismatch path in execute.Run replaces the state reason | Medium evidence ambiguity | Preserve the v2 state reason and test all status-policy permutations with engine round trips | Fixed in v2. Legacy uncertainty displayed |
| v2 testing initially lost delivery_incomplete on status-only interrupted runs | High, valid generated report failed import | Populate state reason on this exit and exercise the existing interruption matrix against both schemas | Fixed before packaging |
| The archive inspector initially sorted by digest, unlike release.py | Medium false rejection | Match the packager's filename order and independently verify all five digests | Corrected, rerun passed |
| site/build.py requires VERSION to agree with the saved demo capture, still 0.1.0 | Blocks public release | With separate authorization regenerate real web evidence and run build.py and check.py | Open. Public website outside scope |
| The candidate workflow requires private visibility. The canonical repository is public | High qualification gap | Retain the private gate, require the three public native smoke jobs before attestation | Workflow syntax checked. Hosted runs pending |
| The CLI pin and available compiler differ | Medium reproducibility | Keep the checked-in CI pin and require native checks with it | Open. Local checks use Go 1.27.5 |
