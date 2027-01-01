# Durable consumer

This standalone fixture uses Python 3.12 or 3.13, `uv`, a native PostgreSQL installation with `initdb` and `pg_ctl` on PATH, and a built Faultline CLI. It requires no private Go package. The Python dependency is pinned in `pyproject.toml` and `uv.lock`.

From the repository root, build and exercise the correct and faulty consumers separately.

```sh
go build -o ./faultline ./cmd/faultline
cd examples/durable-consumer
uv sync --locked --python 3.12
uv run --locked python test_model.py
uv run --locked python verify.py --binary ../../faultline --mode correct
uv run --locked python verify.py --binary ../../faultline --mode compensated
```

The two final commands emit the gate decision as JSON and return 0 and 3 respectively. Run them individually. The compensation retains all accepted HTTP statuses, six reservations, and two remaining units. It duplicates the reservation for A and drops B.

Run the complete database suite with `uv run --locked python verify.py --binary ../../faultline`. The default suite treats expected negative results as successful tests. The single-mode command preserves the gate exit code for required CI use. Other modes are `wrong-amount`, `substitute`, `missing-job`, and `stalled`.

The harness creates a new ephemeral cluster using `initdb`, with a private Unix-domain socket, no TCP database listener, a dedicated database and a fresh schema for every case. It does not accept a database URL or a reset command. Schema creation fails on a duplicate namespace. It stops its own cluster and removes its disposable data directory when done. The HTTP server uses a fresh OS-assigned IPv4 loopback port. All inputs are fictional.

`receipts` deduplicates the tenant/transport-event pair. `decisions` deduplicates the tenant/business-operation pair. `settlements`, reservations, stock and outbox jobs are business state. The accepted path writes all of them transactionally. A valid rejection commits its settlement without reserving stock or producing a job. The controlled faulty paths vary these writes. The observer independently reads the populated expectation table, reservations, settlements, stock and jobs in one read-only repeatable-read transaction. It emits only counts, balance, and completion. The delayed worker marks durable jobs finished after an observation, and a deliberately stalled worker leaves completion pending. The restart case loses the HTTP connection after the transaction commits and starts a new HTTP server against the same isolated schema before retrying the event.

Psycopg and its binary wheel are LGPL-3.0-only and provide PostgreSQL transaction and parameter binding support. The locked typing-extensions dependency is PSF-2.0. The Windows-only tzdata dependency is Apache-2.0. The dependencies are installed locally from their pinned distributions. The fixture is qualified locally on macOS; the data and client code are portable to Unix systems with compatible native PostgreSQL tooling.
