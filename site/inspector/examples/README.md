# Public synthetic inspector examples

These two redacted decision fixtures were captured from the Phase 1 deterministic `balanced` and `compensated` demo handlers. Both report twelve successful deliveries and five matched aggregate checks. The compensated report adds the A and B per-key mismatches. The data contains only fictional public IDs, timings, statuses and counts.

To regenerate a fresh public-only bundle after building the current CLI:

```sh
python3 scripts/phase2_bundle.py ./faultline /new/bundle-directory
```

The runtime reports omit actual state values. A newer capture can have different measured timings while preserving membership, outcomes and counts. The site generator copies exactly `correct.json` and `compensated.json` into its public examples directory. Private reports and raw run evidence are never taken from the workspace by the site build.

The `candidate-correct.json` and `candidate-compensated.json` files are fresh public synthetic captures from 0.3.0-rc.1. They leave the Phase 2 pair intact. The preview generator verifies the candidate report version before selecting those copies, while keeping download links pinned to released v0.2.0.

`candidate-history.json` is a curated redacted gate decision captured from the independent Node.js/SQLite transient-compensation fixture. The candidate preview also exposes `inspector/index.html#history-example`; final state assertions match while the complete committed-history violation assertion fails.

The `rc2-correct.json` and `rc2-compensated.json` pair was regenerated with the 0.3.0-rc.2 CLI using `scripts/phase2_bundle.py`. The `rc2-history.json` and `rc2-sampling.json` files came from the two explicit `transient-history` and `transient-sampling` cases in the standalone lifecycle consumer. `rc2-reduction.json` came from `faultline reduce --fixture barrier` on the same candidate. The candidate homepage uses these sanitized artifacts and the synthetic fixture contract. It labels history continuity unobserved for the sampling decision. The social image is a screenshot of the local candidate homepage with the failing case selected. Prior synthetic fixtures are preserved.
