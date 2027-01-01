# Experimental local MCP server

`faultline mcp` is an optional stdio-only adapter with the explicitly pinned MCP protocol revision `2025-11-25`. It implements initialization, tool capability negotiation, discovery, calls, ping and cancellation for that revision; newer protocol/client compatibility remains unverified. The current protocol specification has changed since that revision. No network listener, inference, shell command tool or automatic editing is available.

Start a read-only server with a trusted explicit local workspace:

```sh
./faultline mcp --workspace /absolute/path/to/reviewed-artifacts
```

A compatible MCP client's local stdio configuration uses:

```json
{"command":"/absolute/path/to/faultline","args":["mcp","--workspace","/absolute/path/to/reviewed-artifacts"]}
```

The read-only tools are `inspect_report` with a workspace-relative report path and `compare_reports` with base/candidate paths. They return bounded summaries (at most 64 assertion rows and the total count). A historical report's failed verdict remains explicit, and a successful inspection is never a passing required policy. Imported reports use the same strict v1/v2 validator. The server rejects absolute paths, traversals, nonregular files and symlink escapes using Go's traversal-resistant root APIs. It does not log client-supplied arguments or unconstrained build strings. Use a trusted directory containing only your intended reports; public report IDs are intended for display.

Execution is disabled by default. To opt in to a reviewed exact scenario, add `--allow-run reviewed.yaml` when starting the local server. At startup it validates and snapshots that scenario before accepting tools; later edits do not change the approved content. At most eight scenarios and eight execution calls per session, one active tool, at most 100 deliveries in an approved scenario, a 15s tool deadline, bounded message/response sizes and existing CLI target/dial and observation controls apply. No arbitrary URLs, execution flags or commands are accepted. Unapproved scenario paths are refused, and every non-pass execution report uses a tool error status with the actual engine verdict. Cancellation stops the owned call and frees its worker. Use only an isolated service where state changes are intended.

To remove, delete the local client's server entry and close the stdio process; no daemon, persistent state, account setting or network resource is created. Local native Darwin verification is through an independent wire client; Linux builds are cross-compiled and Windows MCP serving fails closed until it has a safe qualified platform implementation. Supported client integration must be separately verified. This adapter makes no accuracy claims.

Protocol references: [2025-11-25 transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), [lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), [tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [cancellation](https://modelcontextprotocol.io/specification/2025-11-25/basic/utilities/cancellation), and [Go root APIs](https://go.dev/blog/osroot).
