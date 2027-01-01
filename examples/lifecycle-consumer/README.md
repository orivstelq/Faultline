# Independent order lifecycle and committed history

This standalone Node.js and SQLite consumer uses only the built-in Node HTTP, SQLite and cryptography modules. It was qualified with Node 26.15.0. It requires Node 22.13 or later with `node:sqlite` available. It does not import Go code, need a Go installation, install an npm dependency, or require a development checkout. Copy the directory from the candidate archive to a fresh directory. Use a candidate executable that has the `gate` and `gate-report` commands.

```sh
node --test history.test.mjs
node run.mjs --binary /approved/local/faultline --evidence first-run --paired
node run.mjs --binary /approved/local/faultline --case double-drop
node run.mjs --binary /approved/local/faultline --case correct
```

The single-case commands preserve actual required gate exit codes (3 and 0 respectively). The full suite checks frozen expected results from `expectations.json`. All inputs, tenant and event aliases are synthetic. The runner owns a new private temporary SQLite file for each case, uses an OS-assigned IPv4 loopback origin, and deletes only its disposable directory at exit. The lost-acknowledgement trial reopens its own existing file and verifies exactly one committed effect after retry. No connection to a pre-existing database or an arbitrary network origin is accepted.

The separate `model.mjs` describes six causal batches: create, update, retry update, cancel, retry cancel, and late stale update. Dependencies are between batches; two independent tenants are dispatched concurrently within each batch with seeded timing jitter. Transport events are deduplicated separately from business operation IDs. The observer compares independently declared effects, jobs, orders, and settlements against committed database rows. A late stale update validly rejects without a new business effect.

## Optional history contract

`history.mjs` defines a bounded version-1 history observer contract. `consumer.mjs` serializes business transactions using SQLite `BEGIN IMMEDIATE`. It increments a per-run counter and inserts the actual committed state observation within the same transaction. A rollback removes both. The writer lock and atomic writes establish ordering; a database sequence allocated outside the transaction would not. The read-only observer uses a consistent transaction and compares the terminal watermark to unique contiguous scope-matching committed entries. It requires a terminal delivery count and a maximum of 128 entries. If terminal, bounds, scope, gap or contradiction checks cannot establish continuity, the `violations` field is absent. The required gate cannot pass an absent invariant or unmet history completion. A complete history counts intermediate violations even when the final total is correct.

The `transient-history` case commits an over-capacity order state, then repairs it in a second transaction. All final effect, job, order and settlement checks match; the independent committed-history counter detects the transient violation. `transient-sampling` deliberately checks final state alone and returns a passing final-state verdict while historical continuity is **unobserved**. Requiring history but disabling the observer yields INCONCLUSIVE. Gap and conflicting scope cases are also inconclusive. No history proof is inferred from sample timestamps.

The public CLI uses the existing strict YAML v1 typed assertions and emits report v2 outcomes, leaving scope values and observed state private. The supplemental synthetic history metadata includes counts, terminal watermark and a scope-match boolean, never raw ledger rows. This is an observer-side versioned contract with no new Faultline report version: a real application must independently establish whether its own observer has serialized, atomically recorded effects. Do not attest continuity from an ordinary allocated SQL sequence or final-state sampling.
