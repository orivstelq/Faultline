# Use cases

## Duplicate webhooks and durable effects

A transport-level success can conceal a duplicate business effect and a missing reservation. Start with the [reviewed gate](gate.md) and the [standalone PostgreSQL consumer](../examples/durable-consumer/README.md).

## Asynchronous order lifecycle and committed history

A final snapshot may match after an intermediate committed violation. The [SQLite lifecycle example](../examples/lifecycle-consumer/README.md) shows the committed observer contract, gap checks, and the limits of sampling.

## Required CI gates and local investigation

Run gates on a job-owned loopback service. [Team CI](team-ci.md) documents pins, evidence retention, and failure handling. [Distribution](distribution.md) covers the runner-host Action and verified installer. The [local report inspector](reporting.md#inspect-a-report-locally) supports offline investigation.

## Automation from Go or a local MCP client

Use the [SDK](sdk.md) for typed results and context cancellation. The [experimental MCP adapter](mcp.md) supports read-only inspection by default.
