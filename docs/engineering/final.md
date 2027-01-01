# Final distribution qualification, 0.3.0-rc.2

Candidate is unpublished. The starting audited Git baseline is `f0ccdd8118853dd10cd375397067eab32081496c`; the verified complete Phase 3 intake tree is `d83b58b3288956bc071e9d6d894fd5ddb5507a5a`. The original RC1 archives and Phase 3 evidence are immutable. The final run uses an ignored run-specific source patch, temporary index and reconstruction checks. No actual repository index or remote is modified.

## Reproduction

Run `bash scripts/final_verify.sh` from the reviewed checkout on the matching supported local Darwin host with Go, uv Python 3.12, Node, PostgreSQL, Ruby and the three installed browser engines. It reuses the established Phase 3 acceptance plan without changing the matrix or thresholds. Set `FAULTLINE_PHASE3_COST_EVIDENCE` only to a completed cost run whose two executable SHA-256 values match the freshly rebuilt binaries. The script verifies that identity before reuse. The independent module and MCP wire client use local inputs, controlled fresh loopback services and strict report validation. The final distribution check verifies the native archive install and rollback, Action invocation, fixture formula and OCI layout from the same candidate manifest.

The pinned hosted Go version is 1.26.12; local development measurements use Go 1.27.5 on Darwin ARM64. Local uv 0.13.14, Node 26.15.0 and PostgreSQL 18.7 are recorded in the private run log. The external Go SDK dependency is the existing module dependency and its locked checksum. The installer and Action use Python's standard library; the container generation uses verified archive data without a Docker daemon.

## Acceptance traceability

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Existing loopback and correctness contracts | `internal/scenario`, `internal/execute`, `internal/report`, `internal/gate` | Go, race, CLI smoke, historical compatibility and Phase 3 matrix |
| Compensated effects and committed history | `examples/durable-consumer`, `examples/lifecycle-consumer` | Independent exported clean-directory consumers, seeded pairs, required history |
| Bounded reducer | `internal/reduce` | Original predicate, recurrence, replay, cancellation |
| SDK | `sdk`, `examples/sdk-consumer` | SDK unit and parity tests, new module with local replacement |
| MCP | `internal/mcp`, `internal/cli/mcp.go` | Independent stdio client, malformed and escaped paths, approval and cancellation |
| Action | `integrations/action` | Exact local export, pass/fail/unavailable/checksum/malformed/cancellation |
| Verified artifacts | `scripts/release.py`, `scripts/inspect_archives.py` | Five targets from two isolated source roots, per-archive manifest, native install/rollback |
| Formula and container layout | `distribution` | Fixture-selected platform checksum, formula functional test, byte-identical OCI layouts |
| First-use experience | `site`, `cmd/faultline-browser` | Local link checker and actual browser fixture verdicts, private offline inspection and homepage reflow |

The private run ledger records observed results, first failures, timing, candidate and baseline hashes, final file inventory, patches, and qualification matrix. Generated evidence lives outside published source and is not a release artifact. See [publication checklist](../qualification/final-publication.md) for exact restricted actions and rollback consequences.

## Release decision

Publication remains HOLD until mandatory local and native checks, hosted checks on the exact authorized source, and applicable downstream verification pass. Native runs on other operating systems and CPU architectures, real Homebrew tap installation, Docker runtime, named MCP clients, public module resolution and external adoption need their own evidence. No hosted job, commit, push, deployment, registry publication or outreach has been initiated. Existing stable links remain v0.2.0.

## Observed RC2 local results

The full final verification completed successfully. Phase 3 intake verification also passed before editing. The final clean-directory matrix recorded 24 deterministic faults detected, 15 valid controls passed, zero misses and false blocks, nine inconclusive cases, two expected infrastructure errors, one cancellation, and one sampling-only result with history unobserved. All expected classifications matched. PostgreSQL correct and compensated cases both completed twelve successful requests with the reservation and balance checks matched; their strict gates returned 0 and 3 respectively. The independent SQLite transient history gate failed while the final-state-only gate passed.

Paired recurrence was 12/12 for PostgreSQL, 18/18 for SQLite, 6/6 each for compensated and barrier reduction and replay. Scheduler reduction was 2/6 and scheduler replay 1/2, an explicitly probabilistic fixture. No deterministic reproduction was missed.

| Local check | Outcome |
| --- | --- |
| Go format, vet, test, race, module verification, legacy fixtures and CLI | PASS |
| Full scale and component cost qualification | PASS, 498 samples, no anomalous outcomes, no threshold flags |
| Clean PostgreSQL and Node consumers | PASS |
| SDK independent module and MCP stdio wire client | PASS |
| Action local export and actual runner execution | PASS, gate 0/3/4, checksum 1, cancellation 130, malformed decision rejected |
| Installer, isolated reinstall and source-built v0.2.0 rollback | PASS |
| Homebrew formula fixture | PASS; actual tap install BLOCKED |
| OCI Linux AMD64/ARM64 deterministic layout | PASS; Docker runtime BLOCKED |
| Static site, Chromium, Firefox and WebKit | PASS, 24 pages, 135 local destinations, keyboard/reflow/theme/download and offline inspection checks |
| External adoption, published SDK resolution, named MCP clients, hosted CI | NOT RUN |

The 1,000-delivery, width-32 fast run median was 158.17 ms baseline and 117.51 ms RC2; median RSS was 20.91 MB and 20.68 MB, and report bytes 292,192 and 291,959. Delayed-state medians were 239.94 ms and 269.76 ms, within the predeclared triage threshold. The paired 1,000-delivery local browser warm-open medians were 56.23 ms and 53.52 ms. These are local measurements with variable scheduling and observer timing. Complete measurements and recurrence denominators are retained in the ignored ledger.

Warm-cache clean-directory Node double-drop produced a first required violation in 126 ms; the PostgreSQL template's first required violation took 2.57 s including its isolated database. The independent Go SDK example took 1.13 s including module build and first result. The Action's verified archive-installed passing run took 0.40 s, and the native installation/reinstall/refusal/rollback cycle took 0.68 s. The paced cost run took about five minutes; the subsequent full verification took about 97 seconds.

| Target | Reproducibility | Native execution |
| --- | --- | --- |
| Darwin ARM64 | PASS | PASS on matching Apple Silicon host |
| Darwin AMD64 | PASS | NOT RUN |
| Linux AMD64 | PASS | NOT RUN |
| Linux ARM64 | PASS | NOT RUN |
| Windows AMD64 | PASS | NOT RUN |

Candidate manifest SHA-256: `a9359ac124cdaae53bb3f4d351a79085141bc863be184080dc50b10fdf60ffff`. The measured native executable SHA-256 is `1d284d6822f089cc1c1a491d402b0c1fa669cbf33a5a154bddc520f14efc7488` and matches the native packaged executable byte-for-byte. Each of the five archives was built twice from matching allowlisted clean roots. The original RC1 patch and checksum file have their intake hashes unchanged.

The first independent MCP test failed before handshake because the new test fixture placed `initial_delay` under the schedule mapping. Moving it to the existing execution field produced passing cancellation and approved-run tests. The first new homepage browser invocation used a missing default Playwright binary. Retesting with the existing installed browser executables and isolated Firefox profile passed on all three engines. The first failures and retests remain in the private ledger. The first full-index whitespace check caught a trailing blank line in the SDK example module file. After removal the archives were rebuilt from two clean sources and the unchanged native executable was matched to the existing measurements. The second core and distribution checks passed; editing the running verification script interrupted its final browser invocation. The final script was syntax-checked and executed again from the frozen working source. No acceptance threshold was lowered.

The existing stable release page, checksum and three archive URLs, the public homepage and inspector guide returned HTTP 200 in read-only checks. New candidate pages and distribution destinations remain unpublished. A private-path scan of the extracted candidate archive and built site found no workstation paths. Free space began below the 80 GB warning threshold, at approximately 44.7 GB, and remained above the 40 GB stop threshold; no system-wide runtime or Docker Desktop installation was performed. Incremental spend was $0.

## Recovery

The private ledger contains the full-index binary cumulative patch against the audited commit and the final-cycle patch against the Phase 3 intake tree. Restore only in a new disposable directory. From a repository that contains the recorded base, archive that base into the directory, initialize a temporary Git repository, and stage its files. Verify the staged tree matches the base tree before applying the appropriate patch.

```sh
git apply --check --index /approved/patch
git apply --index /approved/patch
git write-tree
git apply --reverse --check --index /approved/patch
```

Compare `git write-tree` with the final tree identity in the private ledger, including modes and blob identities. A clean-room build using the same release flags must match the measured candidate executable SHA-256. The cumulative patch is sufficient to restore the intended source from the audited public baseline; the incremental patch requires the exact recorded Phase 3 tree. Never apply an incremental patch over the active working checkout. Candidate archives and their manifest are independent immutable files; verify checksums before reinstalling or selecting the preceding version.
