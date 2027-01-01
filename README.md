<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./site/assets/wordmark-light.svg">
  <source media="(prefers-color-scheme: light)" srcset="./site/assets/wordmark-dark.svg">
  <img src="./site/assets/wordmark-dark.svg" alt="Faultline" width="176">
</picture>

Faultline schedules bounded HTTP deliveries to a literal loopback service and checks its business state. A successful HTTP response can still leave inventory below zero. A saved report lets you inspect the evidence and compare two runs offline.

## Quickstart

From the v0.3.0 source, build locally and start a fresh demo in one terminal:

```sh
go build -o ./faultline ./cmd/faultline
./faultline demo --mode balanced --port 8086
```

In a second terminal, run `./faultline gate examples/effects-policy.json`. Stop the first demo and repeat with `--mode compensated`. Both complete twelve HTTP requests, six reservations and two remaining units. The compensated case duplicates A and loses B; its required gate exits 3. See [distribution](docs/distribution.md) for verified installers and integrations and [use cases](docs/use-cases.md) for standalone consumers.

## Verify inventory with Faultline

Build with Go 1.25 or later. These Unix commands use two terminals.

```sh
go build -o ./faultline ./cmd/faultline
./faultline demo --mode inventory --port 8084
```

From the same checkout in the second terminal, reserve six fictional items with each event delivered twice. The [scenario](examples/inventory.yaml) shuffles twelve requests with seed 42. On a fresh instance all five state checks pass.

```sh
evidence=$(mktemp -d)
evidence=$(cd "$evidence" && pwd -P)
./faultline run examples/inventory.yaml --report "$evidence/base.json"
```

Stop the first demo. Start `./faultline demo --mode oversell --port 8084` there. In the second terminal, run the next commands individually. The second run deliberately exits 3. All twelve responses satisfy the HTTP policy, but three business checks fail.

```sh
./faultline run examples/inventory.yaml --report "$evidence/candidate.json"
./faultline diff "$evidence/base.json" "$evidence/candidate.json"
./faultline ui --report "$evidence/base.json"
```

Open the printed local address, choose **Compare report**, then select `candidate.json`. The plan matches. The oversell fixture consumed stock twice per event. The reports omit payloads, paths and state values. Public identifiers are intentionally visible. Stop both processes with Ctrl+C.

![Inventory comparison in the local inspector](site/assets/workbench/comparison.png)

For delayed processing, see [fulfillment and incomplete evidence](docs/quickstart.md#fulfillment-and-incomplete-evidence). See the [workbench guide](https://faultline.sidbajoji.dev/docs/inspector.html), [release notes](docs/0.3.0.md) and [benchmark methodology](docs/benchmarks.md). Windows users can [capture UTF-8 JSON](docs/standalone-quickstart.md) instead of using `--report`.

## macOS source installation

Use a patched Go toolchain. The module requires Go 1.25 or later. The release build uses Go 1.26.12.

```sh
go install github.com/orivstelq/faultline/cmd/faultline@v0.3.0
faultline version
```

Put `GOBIN` on PATH, or the `bin` directory of the first `GOPATH` entry when `GOBIN` is unset. The Go installation contains the executable. The [repository checkout guide](docs/quickstart.md#repository-checkout) covers building and running the examples from source. macOS standalone archives are excluded pending Developer ID signing and notarization.

## Standalone downloads

[Faultline v0.3.0](https://github.com/orivstelq/faultline/releases/tag/v0.3.0) provides standalone archives for these platforms.

| Platform | Download |
| --- | --- |
| Linux AMD64 | [tar.gz](https://github.com/orivstelq/faultline/releases/download/v0.3.0/faultline_0.3.0_linux_amd64.tar.gz) |
| Linux ARM64 | [tar.gz](https://github.com/orivstelq/faultline/releases/download/v0.3.0/faultline_0.3.0_linux_arm64.tar.gz) |
| Windows AMD64 | [ZIP](https://github.com/orivstelq/faultline/releases/download/v0.3.0/faultline_0.3.0_windows_amd64.zip) |

Follow [release verification](docs/release.md#verify-and-use-a-standalone-archive) before extracting. Archives include the executable, examples, and a [standalone quickstart](docs/standalone-quickstart.md). Windows binaries are unsigned and may be blocked by application controls. Atomic `--report` is unavailable on Windows.

## Public integrations

- [Pinned GitHub Action](https://github.com/orivstelq/faultline-action/releases/tag/v0.3.0)
- [Homebrew tap](https://github.com/orivstelq/homebrew-faultline)
- [GHCR multi-platform container](https://github.com/orivstelq/Faultline/pkgs/container/faultline)
- [Go SDK](docs/sdk.md) and [experimental local MCP](docs/mcp.md)
- [Installation commands and version pins](docs/distribution.md)

## Try duplicate delivery

Start the bundled backend in one terminal.

```sh
faultline demo --mode fixed --port 8082
```

From a repository checkout or extracted archive, run the [duplicate delivery scenario](examples/duplicate-fixed.yaml) in a second terminal. For a Go-only installation, save the scenario as `examples/duplicate-fixed.yaml` first.

```sh
faultline run examples/duplicate-fixed.yaml
```

Use `./faultline` or `.\faultline.exe` when running the executable from the current directory. On a fresh demo, Faultline delivers the event twice, verifies that exactly one order exists, and reports `PASS` with exit code 0. Stop the demo with Ctrl+C.

## Documentation and security

- [Quickstart](docs/quickstart.md) covers concurrent duplicate delivery and the bundled examples.
- [CLI](docs/cli.md), [architecture](docs/architecture.md), and [reports, replay, and inspector](docs/reporting.md) describe the command and data contracts.
- [Security policy](SECURITY.md) covers reporting and trust boundaries. Faultline connects only to literal loopback addresses. Use an isolated service you control, since local services can reach external systems or change real state. Reports are unauthenticated.

[Contributing](CONTRIBUTING.md) · [Apache License 2.0](LICENSE)
