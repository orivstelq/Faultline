# Experimental Go SDK

The local `github.com/orivstelq/faultline/sdk` package uses the same validated scenario, execution engine, policy evaluator and report comparator as the CLI. The API is experimental during the 0.x series. No internal Go types appear in its exported interfaces. A `Scenario` is opaque and immutable; a `Report` supports typed read-only overview, assertions, verdict, reason and exact v1/v2 JSON. `Decision` exposes gate v1 status, exit code, reasons and embedded report handles. Zero-value handles cannot pass or serialize as valid evidence.

```go
scenario, err := sdk.ParseScenario(reader)
if err != nil { return err }
result, err := sdk.Run(ctx, scenario)
if err != nil { return err }
if result.ExitCode() != 0 || result.Verdict() != sdk.Pass {
    return fmt.Errorf("required verification: %s", result.Verdict())
}
```

`Plan`, `ReadReport`, `Compare`, `EvaluateGate` and `ReadDecision` expose the corresponding shared behavior. A valid business failure returns a report with its actual exit status, not a Go setup error. A canceled/incomplete attempted run retains its report; cancellation before execution returns a structured error. Use a cancellable context and a regular finite reader (cancellation of a caller-owned blocking reader remains the caller's responsibility). Scenario and report size, time, concurrency, origin and transport limits are the same as the CLI. Imported decisions only support investigation; `EvaluateGate` runs the approved private policy. Errors use bounded codes rather than underlying path or payload strings.

See the [separate consumer module](../examples/sdk-consumer/README.md) and the official [module replacement rules](https://go.dev/ref/mod#go-mod-file-replace). For the v0.3.0 release, use `go get github.com/orivstelq/faultline/sdk@v0.3.0` in an existing Go module. Use a local replacement only when testing an approved prepublication source snapshot. The API remains experimental during the 0.x series.
